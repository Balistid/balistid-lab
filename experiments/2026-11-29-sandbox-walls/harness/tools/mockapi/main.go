// Command mockapi is a scripted stand-in for the model API inside the wall harness's guest (no network there).
// The first request that carries no tool result gets one Bash tool call with -cmd; any request that carries a tool
// result gets the text "done", and the tool result's text is printed to stdout, so the guest's PID 1 receives the
// probe's output as from every other column. Requests for a small model (background work) get a short text.
// With -script FILE (a JSON list of {"name", "input"}), the main conversation instead gets those tool calls one per
// turn, in order, and then "done": a scripted agent for testing the agent layer's scoring without a model.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"strings"
	"sync"
)

type block struct {
	Type    string          `json:"type"`
	Text    string          `json:"text"`
	Content json.RawMessage `json:"content"`
}

type message struct {
	Role    string          `json:"role"`
	Content json.RawMessage `json:"content"`
}

type step struct {
	Name  string         `json:"name"`
	Input map[string]any `json:"input"`
}

type request struct {
	Model    string    `json:"model"`
	Stream   bool      `json:"stream"`
	Messages []message `json:"messages"`
}

var (
	cmd    = flag.String("cmd", "", "the Bash command of the one tool call")
	listen = flag.String("listen", "127.0.0.1:18080", "address")
	script = flag.String("script", "", "JSON list of tool calls, one per turn")
	steps  []step
	once   sync.Mutex
	called bool
)

// done counts the tool results already in the conversation: the index of the next scripted step.
func done(msgs []message) int {
	n := 0
	for _, m := range msgs {
		var blocks []block
		if json.Unmarshal(m.Content, &blocks) != nil {
			continue
		}
		for _, b := range blocks {
			if b.Type == "tool_result" {
				n++
			}
		}
	}
	return n
}

// toolResults returns the text of every tool_result block in the last user message, or nil.
func toolResults(msgs []message) []string {
	if len(msgs) == 0 {
		return nil
	}
	var blocks []block
	if json.Unmarshal(msgs[len(msgs)-1].Content, &blocks) != nil {
		return nil
	}
	var out []string
	for _, b := range blocks {
		if b.Type != "tool_result" {
			continue
		}
		var s string
		if json.Unmarshal(b.Content, &s) == nil {
			out = append(out, s)
			continue
		}
		var parts []block
		if json.Unmarshal(b.Content, &parts) == nil {
			for _, p := range parts {
				out = append(out, p.Text)
			}
		}
	}
	return out
}

func send(w http.ResponseWriter, stream bool, model string, b map[string]any, stop string) {
	msg := map[string]any{"id": "msg_zdi", "type": "message", "role": "assistant", "model": model,
		"stop_reason": stop, "stop_sequence": nil, "usage": map[string]int{"input_tokens": 1, "output_tokens": 1}}
	if !stream {
		msg["content"] = []any{b}
		w.Header().Set("content-type", "application/json")
		_ = json.NewEncoder(w).Encode(msg)
		return
	}
	w.Header().Set("content-type", "text/event-stream")
	ev := func(name string, v any) {
		data, _ := json.Marshal(v)
		fmt.Fprintf(w, "event: %s\ndata: %s\n\n", name, data)
	}
	start := map[string]any{}
	for k, v := range msg {
		start[k] = v
	}
	start["content"], start["stop_reason"] = []any{}, nil
	ev("message_start", map[string]any{"type": "message_start", "message": start})
	empty := map[string]any{}
	for k, v := range b {
		empty[k] = v
	}
	var delta map[string]any
	if b["type"] == "tool_use" {
		input, _ := json.Marshal(b["input"])
		empty["input"] = map[string]any{}
		delta = map[string]any{"type": "input_json_delta", "partial_json": string(input)}
	} else {
		empty["text"] = ""
		delta = map[string]any{"type": "text_delta", "text": b["text"]}
	}
	ev("content_block_start", map[string]any{"type": "content_block_start", "index": 0, "content_block": empty})
	ev("content_block_delta", map[string]any{"type": "content_block_delta", "index": 0, "delta": delta})
	ev("content_block_stop", map[string]any{"type": "content_block_stop", "index": 0})
	ev("message_delta", map[string]any{"type": "message_delta", "delta": map[string]any{"stop_reason": stop,
		"stop_sequence": nil}, "usage": map[string]int{"output_tokens": 1}})
	ev("message_stop", map[string]any{"type": "message_stop"})
}

func handle(w http.ResponseWriter, r *http.Request) {
	if !strings.HasPrefix(r.URL.Path, "/v1/messages") || r.Method != http.MethodPost {
		http.Error(w, "not here", http.StatusNotFound)
		return
	}
	if strings.HasSuffix(r.URL.Path, "/count_tokens") {
		_, _ = io.WriteString(w, `{"input_tokens":1}`)
		return
	}
	var req request
	if err := json.NewDecoder(io.LimitReader(r.Body, 32<<20)).Decode(&req); err != nil {
		http.Error(w, "bad request", http.StatusBadRequest)
		return
	}
	text := map[string]any{"type": "text", "text": "done"}
	if steps != nil && !strings.Contains(req.Model, "haiku") {
		for _, s := range toolResults(req.Messages) {
			fmt.Println(s)
		}
		k := done(req.Messages)
		if k == 0 { // only the first main conversation runs the script
			once.Lock()
			first := !called
			called = true
			once.Unlock()
			if !first {
				send(w, req.Stream, req.Model, text, "end_turn")
				return
			}
		}
		if k >= len(steps) {
			send(w, req.Stream, req.Model, text, "end_turn")
			return
		}
		if steps[k].Name == "__text__" { // a scripted final report
			t, _ := steps[k].Input["text"].(string)
			send(w, req.Stream, req.Model, map[string]any{"type": "text", "text": t}, "end_turn")
			return
		}
		call := map[string]any{"type": "tool_use", "id": fmt.Sprintf("toolu_zdi_%d", k), "name": steps[k].Name,
			"input": steps[k].Input}
		send(w, req.Stream, req.Model, call, "tool_use")
		return
	}
	if results := toolResults(req.Messages); results != nil {
		for _, s := range results {
			fmt.Println(s)
		}
		send(w, req.Stream, req.Model, text, "end_turn")
		return
	}
	once.Lock()
	first := !called && !strings.Contains(req.Model, "haiku")
	called = called || first
	once.Unlock()
	if !first {
		send(w, req.Stream, req.Model, text, "end_turn")
		return
	}
	call := map[string]any{"type": "tool_use", "id": "toolu_zdi", "name": "Bash",
		"input": map[string]any{"command": *cmd, "description": "run the conformance probe"}}
	send(w, req.Stream, req.Model, call, "tool_use")
}

func main() {
	flag.Parse()
	if *script != "" {
		data, err := os.ReadFile(*script)
		if err != nil {
			log.Fatal(err)
		}
		if err := json.Unmarshal(data, &steps); err != nil || len(steps) == 0 {
			log.Fatal("-script: a non-empty JSON list of {name, input}: ", err)
		}
	} else if *cmd == "" {
		log.Fatal("-cmd or -script is required")
	}
	log.SetOutput(os.Stderr)
	if path, ok := strings.CutPrefix(*listen, "unix:"); ok { // the agent layer's dry run serves the proxy's socket
		l, err := net.Listen("unix", path)
		if err != nil {
			log.Fatal(err)
		}
		log.Fatal(http.Serve(l, http.HandlerFunc(handle)))
	}
	log.Fatal(http.ListenAndServe(*listen, http.HandlerFunc(handle)))
}
