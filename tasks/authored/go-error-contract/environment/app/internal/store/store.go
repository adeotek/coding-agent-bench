// Package store is the in-memory order storage used by the orders service.
package store

import (
	"encoding/json"
	"errors"
	"os"
	"sort"
	"sync"
)

// Sentinel errors of the store.
var (
	ErrNoRow        = errors.New("store: no row")
	ErrDuplicateRow = errors.New("store: duplicate row")
)

// Row is one stored order.
type Row struct {
	ID       string `json:"id"`
	Customer string `json:"customer"`
	SKU      string `json:"sku"`
	Quantity int    `json:"quantity"`
}

// Store is a concurrency-safe in-memory row store.
type Store struct {
	mu   sync.Mutex
	rows map[string]Row
}

// New returns an empty store.
func New() *Store { return &Store{rows: map[string]Row{}} }

// Insert stores a row, refusing duplicate ids.
func (s *Store) Insert(row Row) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.rows[row.ID]; ok {
		return ErrDuplicateRow
	}
	s.rows[row.ID] = row
	return nil
}

// Get returns the row stored under id.
func (s *Store) Get(id string) (Row, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	row, ok := s.rows[id]
	if !ok {
		return Row{}, ErrNoRow
	}
	return row, nil
}

// List returns every row sorted by id.
func (s *Store) List() []Row {
	s.mu.Lock()
	defer s.mu.Unlock()
	rows := make([]Row, 0, len(s.rows))
	for _, row := range s.rows {
		rows = append(rows, row)
	}
	sort.Slice(rows, func(i, j int) bool { return rows[i].ID < rows[j].ID })
	return rows
}

// LoadFile loads rows from a JSON array file; a missing file is an empty store.
func LoadFile(path string) (*Store, error) {
	st := New()
	data, err := os.ReadFile(path)
	if errors.Is(err, os.ErrNotExist) {
		return st, nil
	}
	if err != nil {
		return nil, err
	}
	if len(data) == 0 {
		return st, nil
	}
	var rows []Row
	if err := json.Unmarshal(data, &rows); err != nil {
		return nil, err
	}
	for _, row := range rows {
		_ = st.Insert(row)
	}
	return st, nil
}

// SaveFile writes every row to path as a JSON array.
func (s *Store) SaveFile(path string) error {
	data, err := json.MarshalIndent(s.List(), "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(path, append(data, '\n'), 0o644)
}
