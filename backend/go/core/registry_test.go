package core

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func TestRegistrySignedPackages(t *testing.T) {
	dir, err := filepath.Abs("../../../contracts/plugin-api")
	if err != nil {
		t.Fatal(err)
	}
	t.Setenv("IM_REGISTRY_SCHEMAS", dir)
	schemas, err := registrySchemas()
	if err != nil {
		t.Fatal(err)
	}
	fixture, err := os.ReadFile("../../../contracts/fixtures/registry/golden.json")
	if err != nil {
		t.Fatal(err)
	}
	var data struct {
		Positive []struct {
			Name    string
			Request json.RawMessage
			Receipt json.RawMessage
		}
	}
	if err = json.Unmarshal(fixture, &data); err != nil {
		t.Fatal(err)
	}
	for _, sample := range data.Positive {
		t.Run(sample.Name, func(t *testing.T) {
			v, err := registryJSON(sample.Request)
			if err != nil || !schemas.valid("Register", v) {
				t.Fatalf("invalid golden shape %v", err)
			}
			pkg, err := verifyRegistry(v.(regObject), schemas)
			if err != nil {
				t.Fatal(err)
			}
			var receipt regObject
			if err = json.Unmarshal(sample.Receipt, &receipt); err != nil {
				t.Fatal(err)
			}
			if string(regCanonical(pkg.receipt())) != string(regCanonical(receipt)) {
				t.Fatal("receipt mismatch")
			}
		})
	}
}
