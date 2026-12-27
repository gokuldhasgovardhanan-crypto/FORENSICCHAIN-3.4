package main

import (
	"errors"
	"strings"
	"testing"
	"time"

	"github.com/hyperledger/fabric-chaincode-go/v2/pkg/cid"
	"github.com/hyperledger/fabric-chaincode-go/v2/shim"
	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
	"google.golang.org/protobuf/types/known/timestamppb"
)

type stateStub struct {
	shim.ChaincodeStubInterface
	db     map[string][]byte
	events int
}

func (s *stateStub) GetState(k string) ([]byte, error) { return s.db[k], nil }
func (s *stateStub) PutState(k string, v []byte) error { s.db[k] = v; return nil }
func (s *stateStub) SetEvent(_ string, _ []byte) error { s.events++; return nil }
func (s *stateStub) DelState(key string) error         { delete(s.db, key); return nil }
func (s *stateStub) GetTxID() string                   { return strings.Repeat("a", 64) }
func (s *stateStub) GetTxTimestamp() (*timestamppb.Timestamp, error) {
	return timestamppb.New(time.Unix(1000, 0)), nil
}

type testID struct {
	cid.ClientIdentity
	org   string
	write bool
}

func (ti testID) GetMSPID() (string, error) { return ti.org, nil }
func (ti testID) AssertAttributeValue(key, val string) error {
	if key != "fc2.anchor" || val != "true" || !ti.write {
		return errors.New("unlicensed")
	}
	return nil
}
func TestLedgerCheckpoint(t *testing.T) {
	l := Ledger{}
	stub := stateStub{db: map[string][]byte{}}
	ctx := contractapi.TransactionContext{}
	ctx.SetStub(&stub)
	subject := "00000000-0000-4000-a000-00000000aabc"
	first := "00000000-0000-4000-a000-000000000001"
	second := "00000000-0000-4000-a000-000000000002"
	h := strings.Repeat("1", 64)
	next := strings.Repeat("2", 64)

	ctx.SetClientIdentity(testID{org: "UntrustedMSP", write: true})
	if _, err := l.AnchorEvent(&ctx, first, subject, "1", zero, h, "REGISTER", zero); err == nil {
		t.Fatal("foreign organization permitted")
	}
	ctx.SetClientIdentity(testID{org: "Org1MSP", write: false})
	if _, err := l.AnchorEvent(&ctx, first, subject, "1", zero, h, "REGISTER", zero); err == nil {
		t.Fatal("unentitled client permitted")
	}
	ctx.SetClientIdentity(testID{org: "Org1MSP", write: true})
	a, err := l.AnchorEvent(&ctx, first, subject, "1", zero, h, "REGISTER", zero)
	if err != nil || a.Digest != h || a.TxID != stub.GetTxID() {
		t.Fatalf("valid record not written: %v", err)
	}
	dup, err := l.AnchorEvent(&ctx, first, subject, "1", zero, h, "REGISTER", zero)
	if err != nil || dup.TxID != a.TxID || stub.events != 1 {
		t.Fatalf("retry is not idempotent: %v", err)
	}
	if _, err := l.AnchorEvent(&ctx, first, subject, "1", zero, next, "REGISTER", zero); err == nil {
		t.Fatal("id collision permitted")
	}
	if _, err := l.AnchorEvent(&ctx, second, subject, "2", zero, next, "REGISTER", zero); err == nil {
		t.Fatal("unlinked successor permitted")
	}
	if _, err := l.AnchorEvent(&ctx, second, subject, "3", h, next, "EVENT", zero); err == nil {
		t.Fatal("out-of-order write permitted")
	}
	if _, err := l.AnchorEvent(&ctx, second, subject, "2", h, next, "EVENT", zero); err != nil {
		t.Fatal(err)
	}
	out, err := l.GetAnchor(&ctx, second)
	if err != nil || out.Sequence != 2 || out.Previous != h {
		t.Fatalf("checkpoint not recoverable: %v", err)
	}
}

func TestCustodyBinding(t *testing.T) {
	ctx := contractapi.TransactionContext{}
	stub := stateStub{db: map[string][]byte{}}
	ctx.SetStub(&stub)
	l := Ledger{}
	h := func(s string) string { return strings.Repeat(s, 64) }
	subject := "00000000-0000-4000-a000-000000000099"
	send := func(org, id, seq, prev, hash, stage, binding string) error {
		ctx.SetClientIdentity(testID{org: org, write: true})
		_, err := l.AnchorEvent(&ctx, "00000000-0000-4000-a000-00000000000"+id, subject, seq, h(prev), h(hash), stage, h(binding))
		return err
	}
	if send("JudiciaryMSP", "1", "1", "0", "1", "REGISTER", "0") == nil {
		t.Fatal("judicial write accepted")
	}
	if err := send("PoliceMSP", "1", "1", "0", "1", "REGISTER", "0"); err != nil {
		t.Fatal(err)
	}
	if send("LabMSP", "2", "2", "1", "2", "ACCEPT", "a") == nil {
		t.Fatal("accept without request")
	}
	if err := send("PoliceMSP", "2", "2", "1", "2", "REQUEST", "a"); err != nil {
		t.Fatal(err)
	}
	if send("PoliceMSP", "3", "3", "2", "3", "REQUEST", "b") == nil {
		t.Fatal("duplicate pending")
	}
	if send("LabMSP", "3", "3", "2", "3", "ACCEPT", "b") == nil {
		t.Fatal("recipient mismatch")
	}
	if err := send("LabMSP", "3", "3", "2", "3", "ACCEPT", "a"); err != nil {
		t.Fatal(err)
	}
	if send("LabMSP", "4", "4", "3", "4", "ACCEPT", "a") == nil {
		t.Fatal("reused acceptance")
	}
	ctx.SetClientIdentity(testID{org: "JudiciaryMSP"})
	last, err := l.GetHead(&ctx, subject)
	if err != nil || last.Sequence != 3 {
		t.Fatal("judicial read failure")
	}
}
