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
	for _, file := range []string{"golden.json", "surface-v2.1.json"} {
		t.Run(file, func(t *testing.T) { testRegistryFixture(t, schemas, file) })
	}
}

func testRegistryFixture(t *testing.T, schemas regSchemas, file string) {
	fixture, err := os.ReadFile(filepath.Join("../../../contracts/fixtures/registry", file))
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
			if err != nil || !schemas.validRegistration(v.(regObject)) {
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

func TestRegistryWritesByFormat(t *testing.T) {
	t.Setenv("IM_REGISTRY_WRITES", "true")
	t.Setenv("IM_REGISTRY_21_WRITES", "")
	old, err := writesEnabled("2.0")
	if err != nil || !old {
		t.Fatalf("2.0 registration should be enabled: %v", err)
	}
	surface, err := writesEnabled("2.1")
	if err != nil || surface {
		t.Fatalf("2.1 registration should default to disabled: %v", err)
	}
	t.Setenv("IM_REGISTRY_21_WRITES", "wrong")
	if _, err := writesEnabled("2.1"); err == nil {
		t.Fatal("invalid registration configuration accepted")
	}
}
