package pluginhost

import (
	"context"
	"encoding/binary"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

const fid = "00000000-0000-4000-8000-000000000001"
const actor = "00000000-0000-4000-8000-000000000002"

func TestWasmBridgeReplyAndFrame(t *testing.T) {
	source := []byte(fmt.Sprintf(`{"actorId":%q,"pluginId":%q,"version":"1","conversationId":%q}`, actor, fid, fid))
	q := []byte(fmt.Sprintf(`{"type":"query","apiVersion":"1.0","pluginId":%q,"version":"1","conversationId":%q,"query":"members","pageSize":1,"pageToken":""}`, fid, fid))
	page := fmt.Sprintf(`{"type":"query.page","apiVersion":"1.0","pluginId":%q,"version":"1","conversationId":%q,"query":"members","requestPageToken":"","items":[{"userId":%q}],"hasMore":false,"nextPageToken":"","sideEffects":0}`, fid, fid, actor)
	if err := validBridgeReply(q, []byte(page), source); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{strings.Replace(page, actor, "invalid", 1), strings.Replace(page, `"hasMore":false`, `"hasMore":null`, 1), strings.Replace(page, `"userId":`, `"userId":null,"userId":`, 1), strings.Replace(page, `"hasMore":false`, `"hasMore":true`, 1), `{"type":"rejected","reason":"bad\uD800"}`} {
		if validBridgeReply(q, []byte(bad), source) == nil {
			t.Fatal("accepted malformed Core reply")
		}
	}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/__wasm/call" || r.Header.Get("Authorization") != "Bearer local" {
			t.Error("wrong callback binding")
		}
		w.Header().Set("X-Wasm-Violation", "1")
		fmt.Fprint(w, `{"type":"rejected","reason":"limit"}`)
	}))
	defer srv.Close()
	host := newWorkerHost()
	host.coreURL = srv.URL
	ir, iw := io.Pipe()
	or, ow := io.Pipe()
	defer ir.Close()
	defer iw.Close()
	defer or.Close()
	defer ow.Close()
	p := &workerProcess{in: iw, out: or}
	done := make(chan error, 1)
	go func() {
		read := func(want byte) error {
			var h [5]byte
			if _, err := io.ReadFull(ir, h[:]); err != nil {
				return err
			}
			if h[0] != want {
				return fmt.Errorf("frame %c; want %c", h[0], want)
			}
			_, err := io.CopyN(io.Discard, ir, int64(binary.BigEndian.Uint32(h[1:])))
			return err
		}
		write := func(tag byte, b []byte) error {
			h := []byte{tag, 0, 0, 0, 0}
			binary.BigEndian.PutUint32(h[1:], uint32(len(b)))
			_, err := ow.Write(append(h, b...))
			return err
		}
		err := read('M')
		if err == nil {
			err = write('R', nil)
		}
		if err == nil {
			err = read('E')
		}
		if err == nil {
			err = write('Q', q)
		}
		if err == nil {
			err = read('L')
		}
		if err == nil {
			err = write('V', nil)
		}
		done <- err
	}()
	result, err := host.execute(context.Background(), p, "local", []byte("module"), source)
	if err != nil || result != "limit" {
		t.Fatal(result, err)
	}
	if err = <-done; err != nil {
		t.Fatal(err)
	}
}

func TestWasmHostSlots(t *testing.T) {
	h := newWorkerHost()
	if _, ok := h.reserve("one"); !ok {
		t.Fatal("first slot unavailable")
	}
	if _, ok := h.reserve("one"); ok {
		t.Fatal("accepted duplicate instance")
	}
	if _, ok := h.reserve("two"); !ok {
		t.Fatal("second slot unavailable")
	}
	if _, ok := h.reserve("three"); ok {
		t.Fatal("accepted a third instance")
	}
}
