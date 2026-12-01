package core

import (
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
)

func regDamaged() error { return fail(500, "REGISTRY_CONTENT_DAMAGED", "Registry content is damaged.") }
func registryDir() string {
	if s := os.Getenv("IM_REGISTRY_VOLUME"); s != "" {
		return s
	}
	return "/var/lib/im/registry"
}
func registryRead(hash string) ([]byte, error) {
	if !fullMatch("[0-9a-fA-F]{64}", hash) {
		return nil, regDamaged()
	}
	hash = strings.ToLower(hash) // v1 preserves the original digest spelling in its response.
	// Check the volume itself first: an unavailable mount is an operating failure.
	root := registryDir()
	dir, err := os.Stat(root)
	if err != nil {
		return nil, err
	}
	if !dir.IsDir() {
		return nil, fmt.Errorf("registry volume is not a directory")
	}
	path := filepath.Join(root, hash)
	entry, err := os.Lstat(path)
	if errors.Is(err, os.ErrNotExist) {
		return nil, regDamaged()
	}
	if err != nil {
		return nil, err
	}
	if !entry.Mode().IsRegular() {
		return nil, regDamaged()
	}
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	if digest(b) != hash {
		return nil, regDamaged()
	}
	return b, nil
}
func registryPublish(hash string, b []byte) (err error) {
	dir := registryDir()
	f, err := os.CreateTemp(dir, ".publishing-")
	if err != nil {
		return err
	}
	defer func() {
		if cleanup := os.Remove(f.Name()); cleanup != nil {
			err = errors.Join(err, cleanup)
		}
	}()
	n, writeErr := f.Write(b)
	if writeErr == nil && n != len(b) {
		writeErr = io.ErrShortWrite
	}
	if writeErr == nil {
		writeErr = f.Sync()
	}
	if closeErr := f.Close(); closeErr != nil {
		writeErr = errors.Join(writeErr, closeErr)
	}
	if writeErr != nil {
		return writeErr
	}
	if err = os.Link(f.Name(), filepath.Join(dir, hash)); err != nil && !errors.Is(err, os.ErrExist) {
		return err
	}
	root, err := os.Open(dir)
	if err != nil {
		return err
	}
	syncErr := root.Sync()
	if closeErr := root.Close(); closeErr != nil {
		syncErr = errors.Join(syncErr, closeErr)
	}
	if syncErr != nil {
		return syncErr
	}
	if _, err = registryRead(hash); err != nil {
		return fmt.Errorf("verify published registry bytes: %w", err)
	}
	return nil
}
