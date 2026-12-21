package core

import (
	"bytes"
	"crypto/ed25519"
	"crypto/sha256"
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"unicode/utf8"
)

const registryBodyLimit = 8 << 20

type regObject = map[string]any

func regInvalid() error        { return fail(400, "VALIDATION_FAILED", "Registry request is invalid.") }
func digest(raw []byte) string { sum := sha256.Sum256(raw); return hex.EncodeToString(sum[:]) }

// encoding/json replaces isolated UTF-16 escapes. Check them before decoding.
func registryJSON(raw []byte) (any, error) {
	if !utf8.Valid(raw) || !json.Valid(raw) {
		return nil, regInvalid()
	}
	for i := 0; i < len(raw); i++ {
		if raw[i] != '\\' {
			continue
		}
		i++
		if raw[i] != 'u' {
			continue
		}
		value, _ := strconv.ParseUint(string(raw[i+1:i+5]), 16, 16) // syntax verified above
		i += 4
		if value >= 0xdc00 && value <= 0xdfff {
			return nil, regInvalid()
		}
		if value >= 0xd800 && value <= 0xdbff {
			if len(raw) < i+7 || raw[i+1] != '\\' || raw[i+2] != 'u' {
				return nil, regInvalid()
			}
			low, _ := strconv.ParseUint(string(raw[i+3:i+7]), 16, 16)
			if low < 0xdc00 || low > 0xdfff {
				return nil, regInvalid()
			}
			i += 6
		}
	}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	return registryValue(d, 0)
}
func registryValue(d *json.Decoder, depth int) (any, error) {
	if depth > 32 {
		return nil, regInvalid()
	} // deepest accepted Register/View is below this
	t, err := d.Token()
	if err != nil {
		return nil, err
	}
	switch t {
	case json.Delim('{'):
		m := regObject{}
		for d.More() {
			k, err := d.Token()
			if err != nil {
				return nil, err
			}
			name := k.(string)
			if _, ok := m[name]; ok {
				return nil, regInvalid()
			}
			m[name], err = registryValue(d, depth+1)
			if err != nil {
				return nil, err
			}
		}
		_, err = d.Token()
		return m, err
	case json.Delim('['):
		a := []any{}
		for d.More() {
			v, err := registryValue(d, depth+1)
			if err != nil {
				return nil, err
			}
			a = append(a, v)
		}
		_, err = d.Token()
		return a, err
	default:
		return t, nil
	}
}

type regShape struct {
	Ref                                      string     `json:"$ref"`
	OneOf                                    []regShape `json:"oneOf"`
	Const                                    any
	Enum                                     []string
	Type, Pattern, Format                    string
	Required                                 []string
	Properties                               map[string]regShape
	Items                                    *regShape
	AdditionalProperties                     *bool
	MinItems, MaxItems, MinLength, MaxLength int
	UniqueItems                              bool
}
type regSchemas map[string]regShape

// Registry 2.1 reuses individual properties and array element definitions from 2.0.
func (schemas regSchemas) index(path string, shape regShape) {
	schemas[path] = shape
	for name, prop := range shape.Properties {
		schemas.index(path+"/properties/"+name, prop)
	}
	if shape.Items != nil {
		schemas.index(path+"/items", *shape.Items)
	}
}

var registrySchemas = sync.OnceValues(func() (regSchemas, error) {
	schemas := regSchemas{}
	dir := os.Getenv("IM_REGISTRY_SCHEMAS")
	if dir == "" {
		dir = "/run/im-registry-schema"
	}
	for _, entry := range []struct{ name, prefix string }{{"registry-v2.schema.json", ""}, {"registry-v2.1.schema.json", "2.1/"}, {"registry-v2.2.schema.json", "2.2/"}, {"v1.schema.json", "v1/"}} {
		raw, err := os.ReadFile(filepath.Join(dir, entry.name))
		if err != nil {
			return nil, err
		}
		var doc struct {
			Defs map[string]regShape `json:"$defs"`
		}
		if err = json.Unmarshal(raw, &doc); err != nil {
			return nil, err
		}
		for k, v := range doc.Defs {
			schemas.index(entry.prefix+k, v)
		}
	}
	return schemas, nil
})
var regPatterns sync.Map

func fullMatch(pattern, s string) bool {
	if re, ok := regPatterns.Load(pattern); ok {
		return re.(*regexp.Regexp).MatchString(s)
	}
	// JSON Schema uses noncapturing groups; captures have no effect here.
	re := regexp.MustCompile(`\A(` + strings.ReplaceAll(pattern, "(?:", "(") + `)\z`)
	regPatterns.Store(pattern, re)
	return re.MatchString(s)
}
func (schemas regSchemas) matches(v any, s regShape, prefix string) bool {
	if s.Ref != "" {
		document, path, ok := strings.Cut(s.Ref, "#/$defs/")
		if !ok {
			panic("invalid registry schema reference " + s.Ref)
		}
		switch document {
		case "":
			// Local references resolve in the document containing this shape.
		case "registry-v2.schema.json":
			prefix = ""
		case "./v1.schema.json":
			prefix = "v1/"
		default:
			panic("unknown registry schema document " + document)
		}
		name := prefix + path
		def, ok := schemas[name]
		if !ok {
			panic("unknown registry schema " + name)
		}
		return schemas.matches(v, def, prefix)
	}
	if len(s.OneOf) > 0 {
		n := 0
		for _, alt := range s.OneOf {
			if schemas.matches(v, alt, prefix) {
				n++
			}
		}
		return n == 1
	}
	str, isString := v.(string)
	if s.Const != nil {
		return isString && str == s.Const
	}
	if len(s.Enum) > 0 {
		return isString && slices.Contains(s.Enum, str)
	}
	switch s.Type {
	case "object":
		obj, ok := v.(regObject)
		if !ok {
			return false
		}
		for _, key := range s.Required {
			if _, ok := obj[key]; !ok {
				return false
			}
		}
		for k, val := range obj {
			nested, ok := s.Properties[k]
			if !ok {
				if s.AdditionalProperties != nil && !*s.AdditionalProperties {
					return false
				}
				continue
			}
			if !schemas.matches(val, nested, prefix) {
				return false
			}
		}
	case "array":
		a, ok := v.([]any)
		if !ok || len(a) < s.MinItems || s.MaxItems > 0 && len(a) > s.MaxItems {
			return false
		}
		seen := map[string]bool{}
		for _, val := range a {
			if !schemas.matches(val, *s.Items, prefix) {
				return false
			}
			if s.UniqueItems {
				key := val.(string)
				if seen[key] {
					return false
				}
				seen[key] = true
			}
		}
	case "string":
		n := utf8.RuneCountInString(str)
		return isString && n >= s.MinLength && (s.MaxLength == 0 || n <= s.MaxLength) && (s.Pattern == "" || fullMatch(s.Pattern, str)) && (s.Format != "uuid" || groupID.MatchString(strings.ToLower(str)))
	default:
		panic("unsupported registry shape " + s.Type)
	}
	return true
}
func (schemas regSchemas) valid(name string, v any) bool {
	return schemas.validIn("", name, v)
}

func (schemas regSchemas) validIn(prefix, name string, v any) bool {
	shape, ok := schemas[prefix+name]
	if !ok {
		panic("missing registry shape " + name)
	}
	return schemas.matches(v, shape, prefix)
}

func registrationPrefix(m regObject) string {
	if m["apiVersion"] == "2.2" {
		return "2.2/"
	}
	if m["apiVersion"] == "2.1" {
		return "2.1/"
	}
	return ""
}

func (schemas regSchemas) validRegistration(obj regObject) bool {
	pkg, _ := obj["package"].(regObject)
	m, _ := pkg["manifest"].(regObject)
	return schemas.validIn(registrationPrefix(m), "Register", obj)
}

// The validated package contains only ASCII names and signed enum/path/base64
// strings. encoding/json sorts map keys; no approved string needs HTML escaping.
func regCanonical(v any) []byte {
	b, err := json.Marshal(v)
	if err != nil {
		panic(err)
	}
	return b
}
func regBase64(v any) ([]byte, bool) {
	s := v.(string)
	b, err := base64.StdEncoding.Strict().DecodeString(s)
	return b, err == nil && base64.StdEncoding.EncodeToString(b) == s
}

func validWasm(b []byte) bool {
	if !bytes.HasPrefix(b, []byte{0, 97, 115, 109, 1, 0, 0, 0}) {
		return false
	}
	b = b[8:]
	last := 0
	for len(b) > 0 {
		id := int(b[0])
		b = b[1:]
		rank := id * 2
		if id == 12 {
			rank = 19
		}
		if id > 12 || id != 0 && rank <= last {
			return false
		}
		if id != 0 {
			last = rank
		}
		n, consumed := binary.Uvarint(b)
		if consumed <= 0 || consumed > 5 || n > 0xffffffff || n > uint64(len(b)-consumed) {
			return false
		}
		b = b[consumed+int(n):]
	}
	return true
}
func validBMP(b []byte) bool {
	if len(b) < 54 || string(b[:2]) != "BM" {
		return false
	}
	u := func(i int) uint32 { return binary.LittleEndian.Uint32(b[i:]) }
	w, h := u(18), u(22)
	if w < 1 || w > 1024 || h < 1 || h > 1024 {
		return false
	}
	pixels := ((w*3 + 3) / 4) * 4 * h
	return u(2) == uint32(len(b)) && u(6) == 0 && u(10) == 54 && u(14) == 40 && u(26) == (24<<16|1) && u(30) == 0 && (u(34) == 0 || u(34) == pixels) && u(46) == 0 && u(50) == 0 && uint32(len(b)) == 54+pixels
}

var cssRules = regexp.MustCompile(`^[ \t\r\n]*(\.[a-z][a-z0-9-]{0,47}[ \t\r\n]*\{[ \t\r\n]*((background-color|color)[ \t\r\n]*:[ \t\r\n]*#[a-fA-F0-9]{6}[ \t\r\n]*;[ \t\r\n]*)+\}[ \t\r\n]*)+$`)

func registryRole(path string, b []byte, m regObject, schemas regSchemas) (string, error) {
	if path == m["backendEntry"] {
		if validWasm(b) {
			return "BACKEND", nil
		}
		return "", regInvalid()
	}
	if strings.HasSuffix(path, ".bmp") {
		if validBMP(b) {
			return "RESOURCE", nil
		}
		return "", regInvalid()
	}
	if !utf8.Valid(b) {
		return "", regInvalid()
	}
	for _, v := range b {
		if v < 32 && v != 9 && v != 10 && v != 13 || v == 127 {
			return "", regInvalid()
		}
	}
	if path == m["rendererEntry"] {
		if m["executionType"] == "DECLARATIVE_UI" {
			v, err := registryJSON(b)
			if err != nil {
				return "", err
			}
			if !schemas.valid("View", v) {
				return "", regInvalid()
			}
		} else if strings.Trim(string(b), " \t\r\n\u000b\u000c\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff") == "" {
			return "", regInvalid()
		}
		return "RENDERER", nil
	}
	if path == "ui/render.css" {
		if m["executionType"] != "DECLARATIVE_UI" && cssRules.Match(b) {
			return "RESOURCE", nil
		}
	} else if strings.HasPrefix(path, "ui/assets/") && strings.HasSuffix(path, ".txt") {
		return "RESOURCE", nil
	}
	return "", regInvalid()
}

type regPackage struct {
	m                                         regObject
	id, hash, plugin, version, kind, renderer string
	format, validator                         string
	key, raw                                  []byte
	backend                                   *string
}

func verifyRegistry(obj regObject, schemas regSchemas) (regPackage, error) {
	pkg := obj["package"].(regObject)
	m := pkg["manifest"].(regObject)
	p := regPackage{m: m, id: obj["requestId"].(string), hash: obj["packageHash"].(string), plugin: m["pluginId"].(string), version: m["version"].(string), kind: m["executionType"].(string)}
	p.format = m["apiVersion"].(string)
	p.validator = schemas[registrationPrefix(m)+"Receipt/properties/validatorVersion"].Const.(string)
	perms := m["permissions"].([]any)
	if p.format == "2.2" {
		for _, required := range []string{"ui.message_renderer", "event.message.created", "event.poll.vote", "action.send_plugin_message", "action.record_vote"} {
			if !slices.Contains(perms, any(required)) {
				return p, regInvalid()
			}
		}
	}
	used := map[string]bool{}
	slots := map[string]bool{}
	classes := map[string]string{"ui": "ui", "action": "actions", "event": "events", "query": "queries"}
	for _, perm := range perms {
		part, name, _ := strings.Cut(perm.(string), ".")
		used[classes[part]] = true
		if part == "ui" {
			slots[name] = true
		}
	}
	caps := m["capabilities"].([]any)
	ss := m["slots"].([]any)
	if !used["ui"] || len(used) != len(caps) || len(slots) != len(ss) {
		return p, regInvalid()
	}
	for _, v := range caps {
		if !used[v.(string)] {
			return p, regInvalid()
		}
	}
	for _, v := range ss {
		if !slots[v.(string)] {
			return p, regInvalid()
		}
	}
	files, payloads := pkg["files"].([]any), pkg["payloads"].([]any)
	if len(files) != len(payloads) {
		return p, regInvalid()
	}
	prev := ""
	total := 0
	for i, row := range files {
		f, payload := row.(regObject), payloads[i].(regObject)
		path := f["path"].(string)
		if path <= prev || path != payload["path"] {
			return p, regInvalid()
		}
		prev = path
		b, ok := regBase64(payload["base64"])
		total += len(b)
		if !ok || len(b) > 1<<20 || total > 4<<20 {
			return p, regInvalid()
		}
		h := digest(b)
		if h != f["sha256"] {
			return p, regInvalid()
		}
		role, err := registryRole(path, b, m, schemas)
		if err != nil {
			return p, err
		}
		if role != f["role"] {
			return p, regInvalid()
		}
		if role == "RENDERER" {
			p.renderer = h
		}
		if role == "BACKEND" {
			p.backend = &h
		}
	}
	key, ok := regBase64(m["signerKey"])
	sig, okSig := regBase64(pkg["signature"])
	if !ok || !okSig || len(key) != ed25519.PublicKeySize || p.renderer == "" || p.kind == "BUSINESS" && p.backend == nil {
		return p, regInvalid()
	}
	p.key = key
	if !ed25519.Verify(key, regCanonical(regObject{"files": files, "manifest": m}), sig) {
		return p, regInvalid()
	}
	p.raw = regCanonical(pkg)
	if digest(p.raw) != p.hash {
		return p, regInvalid()
	}
	return p, nil
}
func (p regPackage) receipt() regObject {
	return regObject{"requestId": p.id, "pluginId": p.plugin, "version": p.version, "executionType": p.kind, "packageHash": p.hash, "rendererHash": p.renderer, "validatorVersion": p.validator, "result": "VERIFIED"}
}
