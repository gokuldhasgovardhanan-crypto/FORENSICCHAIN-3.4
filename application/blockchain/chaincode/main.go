package main

// Evidence content, names, categories and serials never go to this ledger.
// App-side access control validates business operations before submitting a digest.
import (
	"encoding/json"
	"fmt"
	"github.com/hyperledger/fabric-chaincode-go/v2/shim"
	"os"
	"regexp"
	"strconv"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

type Anchor struct {
	MSP       string `json:"msp"`
	Stage     string `json:"stage"`
	Binding   string `json:"binding"`
	EventID   string "json:\"event_id\""
	Subject   string "json:\"subject\""
	Sequence  int    "json:\"sequence\""
	Previous  string "json:\"previous\""
	Digest    string "json:\"digest\""
	TxID      string "json:\"tx_id\""
	Timestamp string "json:\"transaction_timestamp\""
}

type Ledger struct{ contractapi.Contract }

var idPattern = regexp.MustCompile("^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
var digestPattern = regexp.MustCompile("^[0-9a-f]{64}$")

const zero = "0000000000000000000000000000000000000000000000000000000000000000"

func member(ctx contractapi.TransactionContextInterface) error {
	msp, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return err
	}
	switch msp {
	case "Org1MSP", "Org2MSP", "Org3MSP", "PoliceMSP", "LabMSP", "JudiciaryMSP":
		return nil
	}
	return fmt.Errorf("unapproved organisation")
}

func (l *Ledger) GetAnchor(ctx contractapi.TransactionContextInterface, eventID string) (*Anchor, error) {
	if err := member(ctx); err != nil {
		return nil, err
	}
	if !idPattern.MatchString(eventID) {
		return nil, fmt.Errorf("invalid event ID")
	}
	data, err := ctx.GetStub().GetState("event:" + eventID)
	if err != nil {
		return nil, err
	}
	if data == nil {
		return nil, fmt.Errorf("ANCHOR_NOT_FOUND")
	}
	var a Anchor
	if err = json.Unmarshal(data, &a); err != nil {
		return nil, err
	}
	return &a, nil
}

func (l *Ledger) GetHead(ctx contractapi.TransactionContextInterface, subject string) (*Anchor, error) {
	if err := member(ctx); err != nil {
		return nil, err
	}
	if !idPattern.MatchString(subject) {
		return nil, fmt.Errorf("invalid subject")
	}
	b, err := ctx.GetStub().GetState("head:" + subject)
	if err != nil {
		return nil, err
	}
	if b == nil {
		return nil, fmt.Errorf("HEAD_NOT_FOUND")
	}
	var head Anchor
	if err = json.Unmarshal(b, &head); err != nil {
		return nil, err
	}
	return &head, nil
}

func (l *Ledger) AnchorEvent(ctx contractapi.TransactionContextInterface, eventID, subject, sequence, previous, digest, stage, binding string) (*Anchor, error) {
	if err := member(ctx); err != nil {
		return nil, err
	}
	if err := ctx.GetClientIdentity().AssertAttributeValue("fc2.anchor", "true"); err != nil {
		return nil, fmt.Errorf("an authorised anchor identity is required")
	}
	org, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil || (org != "Org1MSP" && org != "Org2MSP" && org != "PoliceMSP" && org != "LabMSP") {
		return nil, fmt.Errorf("read-only organisation")
	}
	if !digestPattern.MatchString(binding) {
		return nil, fmt.Errorf("invalid binding")
	}
	n, err := strconv.Atoi(sequence)
	if err != nil || n < 1 || n > 10000000 || !idPattern.MatchString(eventID) || !idPattern.MatchString(subject) ||
		!digestPattern.MatchString(previous) || !digestPattern.MatchString(digest) {
		return nil, fmt.Errorf("invalid checkpoint")
	}
	stub := ctx.GetStub()
	raw, err := stub.GetState("event:" + eventID)
	if err != nil {
		return nil, err
	}
	if raw != nil {
		var old Anchor
		if err = json.Unmarshal(raw, &old); err != nil {
			return nil, err
		}
		if old.MSP != org || old.Stage != stage || old.Binding != binding || old.Subject != subject || old.Sequence != n || old.Previous != previous || old.Digest != digest {
			return nil, fmt.Errorf("checkpoint ID collision")
		}
		return &old, nil
	}
	key := "head:" + subject
	head, err := stub.GetState(key)
	if err != nil {
		return nil, err
	}
	if len(head) == 0 {
		if n != 1 || previous != zero {
			return nil, fmt.Errorf("first checkpoint must be sequence one")
		}
	} else {
		var prior Anchor
		if err = json.Unmarshal(head, &prior); err != nil {
			return nil, err
		}
		if n != prior.Sequence+1 || previous != prior.Digest {
			return nil, fmt.Errorf("checkpoint out of sequence")
		}
	}
	pendingKey := "pending:" + subject
	pending, err := stub.GetState(pendingKey)
	if err != nil {
		return nil, err
	}
	switch stage {
	case "REGISTER":
		if n != 1 || binding != zero {
			return nil, fmt.Errorf("invalid enrollment")
		}
	case "EVENT":
		if n <= 1 || binding != zero {
			return nil, fmt.Errorf("invalid event")
		}
	case "REQUEST":
		if n <= 1 || binding == zero || len(pending) > 0 {
			return nil, fmt.Errorf("invalid transfer request")
		}
		if err = stub.PutState(pendingKey, []byte(binding)); err != nil {
			return nil, err
		}
	case "ACCEPT", "REJECT":
		if n <= 1 || binding == zero || string(pending) != binding {
			return nil, fmt.Errorf("request mismatch")
		}
		if err = stub.DelState(pendingKey); err != nil {
			return nil, err
		}
	default:
		return nil, fmt.Errorf("unsupported stage")
	}
	ts, err := stub.GetTxTimestamp()
	if err != nil {
		return nil, err
	}
	a := Anchor{
		MSP: org, Stage: stage, Binding: binding, EventID: eventID, Subject: subject, Sequence: n, Previous: previous, Digest: digest,
		TxID: stub.GetTxID(), Timestamp: time.Unix(ts.Seconds, int64(ts.Nanos)).UTC().Format(time.RFC3339Nano),
	}
	encoded, err := json.Marshal(a)
	if err != nil {
		return nil, err
	}
	if err = stub.PutState("event:"+eventID, encoded); err != nil {
		return nil, err
	}
	if err = stub.PutState(key, encoded); err != nil {
		return nil, err
	}
	if err = stub.SetEvent("EvidenceDigestAnchored", encoded); err != nil {
		return nil, err
	}
	return &a, nil
}

func main() {
	cc, err := contractapi.NewChaincode(&Ledger{})
	if err != nil {
		panic(err)
	}
	if id := os.Getenv("FC24_CC_ID"); id != "" {
		server := shim.ChaincodeServer{CCID: id, Address: "127.0.0.1:12999", CC: cc, TLSProps: shim.TLSProperties{Disabled: true}}
		if err = server.Start(); err != nil {
			panic(err)
		}
		return
	}
	if err = cc.Start(); err != nil {
		panic(err)
	}
}
