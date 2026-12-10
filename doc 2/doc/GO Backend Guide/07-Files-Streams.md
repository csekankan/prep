# Chapter 07 ⭐ — Files and Streams

## What you'll learn
- What a **stream** is and why backends rely on them
- `io.Reader` and `io.Writer`: the two most important interfaces in Go
- Reading and writing files (small and huge)
- Buffering, line-by-line reading, chunked reading
- Chaining streams: compress + hash + save in one pass
- JSON, CSV and binary formats (serialization)
- Safe file writes, large-file processing, log files

---

## 1. What is a stream?

Imagine moving water from a tank to a garden:
- **Option A**: carry the whole tank at once. Impossible if the tank is huge.
- **Option B**: connect a **pipe** and let the water flow a bit at a time.

A **stream** is option B for data. Instead of loading a 10 GB file into memory (your server has maybe 1 GB),
you read a small piece (say 32 KB), process it, then read the next piece. Memory use stays small no matter how big
the data is.

Streams are everywhere in a backend:
- reading/writing files
- network connections (Chapter 09): bytes arrive over time
- HTTP request and response bodies (Chapter 10)
- compression, encryption, hashing

Go uses **one simple idea for all of them**, so once you learn it here, it works everywhere.

---

## 2. `io.Reader` and `io.Writer`

```go
type Reader interface {
	Read(p []byte) (n int, err error) // fill p with up to len(p) bytes; return how many
}

type Writer interface {
	Write(p []byte) (n int, err error) // write the bytes in p
}
```

That's all. Anything with a `Read` method is a Reader: a file, a network connection, an HTTP body, a string,
a gzip decompressor. Anything with `Write` is a Writer: a file, a connection, the terminal (`os.Stdout`),
a hash calculator.

### Reading from a Reader by hand

```go
package main

import (
	"fmt"
	"io"
	"strings"
)

func main() {
	r := strings.NewReader("hello streaming world") // a Reader over a string
	buf := make([]byte, 8)                          // read 8 bytes at a time

	for {
		n, err := r.Read(buf)
		if n > 0 {
			fmt.Printf("got %d bytes: %q\n", n, buf[:n]) // ALWAYS use the n bytes first
		}
		if err == io.EOF { // EOF = "End Of File": no more data. Not a failure.
			break
		}
		if err != nil {
			fmt.Println("error:", err)
			return
		}
	}
}
```

Output:

```
got 8 bytes: "hello st"
got 8 bytes: "reaming "
got 5 bytes: "world"
```

**Rules of `Read` (important for networking later):**
1. It may return **fewer bytes than you asked for**, even when more data is coming. That's normal.
2. It can return data **and** an error in the same call, so handle `n` bytes before checking `err`.
3. `io.EOF` means "finished cleanly".

You'll rarely write this loop yourself; the helpers below do it for you.

---

## 3. The helper toolbox

```go
io.Copy(dst, src)            // move everything from a Reader to a Writer, 32 KB at a time
io.CopyN(dst, src, n)        // move exactly n bytes
io.ReadAll(r)                // read everything into memory (ONLY for small data!)
io.ReadFull(r, buf)          // fill buf completely, or return an error
io.LimitReader(r, max)       // a Reader that stops after max bytes (protects you from huge inputs)
io.TeeReader(r, w)           // whatever is read from r is also written to w (like a T-shaped pipe joint)
io.MultiReader(r1, r2)       // read r1 then r2 as one stream
io.MultiWriter(w1, w2)       // every write goes to both w1 and w2
io.Discard                   // a Writer that throws data away
```

Example: copy a file to the terminal using a fixed 32 KB of memory, whatever the file size:

```go
f, err := os.Open("big.log")
if err != nil {
	log.Fatal(err)
}
defer f.Close()
io.Copy(os.Stdout, f)
```

---

## 4. Files

### Small files: read or write all at once

```go
data, err := os.ReadFile("config.json") // whole file into memory
if err != nil {
	return err
}

err = os.WriteFile("out.txt", []byte("hello\n"), 0o644) // create or overwrite
```

`0o644` is the file **permission** (Unix): the owner can read and write; others can read.

### Opening files with options

```go
f, err := os.Open("in.txt")    // read-only
f, err = os.Create("out.txt")  // write; creates or truncates (empties) the file

// Append to a log file, create it if missing
f, err = os.OpenFile("app.log", os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
if err != nil {
	return err
}
defer f.Close()
fmt.Fprintln(f, "server started") // fmt can print to any Writer
```

### Directories

```go
os.MkdirAll("data/2026/12", 0o755) // create nested folders
entries, _ := os.ReadDir(".")
for _, e := range entries {
	fmt.Println(e.Name(), e.IsDir())
}

// Walk all files in a tree
filepath.WalkDir("logs", func(path string, d fs.DirEntry, err error) error {
	if err != nil {
		return err
	}
	if !d.IsDir() && strings.HasSuffix(path, ".log") {
		fmt.Println(path)
	}
	return nil
})

// Does a file exist?
if _, err := os.Stat("x.txt"); errors.Is(err, fs.ErrNotExist) {
	fmt.Println("missing")
}

// Temporary file (deleted when done)
tmp, _ := os.CreateTemp("", "upload-*.bin")
defer os.Remove(tmp.Name())

// Build paths safely (handles / vs \ on different systems)
p := filepath.Join("data", "users", "42.json")
```

---

## 5. Buffering: fewer trips to the disk

Every `Read`/`Write` on a file is a request to the operating system (a "system call"), which is relatively slow.
A **buffer** collects many small operations into a few big ones.

### Reading line by line (`bufio.Scanner`)

```go
package main

import (
	"bufio"
	"fmt"
	"strings"
)

func main() {
	input := "INFO started\nERROR db down\nINFO request ok\n"
	sc := bufio.NewScanner(strings.NewReader(input)) // works the same with a file

	errors := 0
	for sc.Scan() { // reads one line per loop
		line := sc.Text()
		if strings.HasPrefix(line, "ERROR") {
			errors++
		}
	}
	if err := sc.Err(); err != nil {
		fmt.Println("read error:", err)
	}
	fmt.Println("errors:", errors) // errors: 1
}
```

⚠️ By default a Scanner fails on lines longer than **64 KB**. For long lines, raise the limit:

```go
sc.Buffer(make([]byte, 0, 64*1024), 10*1024*1024) // allow lines up to 10 MB
```

### Writing with a buffer (`bufio.Writer`)

```go
f, _ := os.Create("report.csv")
defer f.Close()
w := bufio.NewWriter(f)
for i := range 100000 {
	fmt.Fprintf(w, "%d,item-%d\n", i, i) // goes to memory first
}
if err := w.Flush(); err != nil { // push the remaining buffered data to the file — DON'T FORGET
	return err
}
```

---

## 6. Chaining streams (the superpower) ⭐

Because everything is a Reader or Writer, you can connect them like pipe pieces.
Example: read data, **compute its SHA-256 fingerprint**, **compress it**, and **save it**, all in one pass and with
constant memory:

```go
package main

import (
	"compress/gzip"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io"
	"os"
	"strings"
)

func saveCompressed(src io.Reader, path string) (string, error) {
	f, err := os.Create(path)
	if err != nil {
		return "", err
	}
	defer f.Close()

	zw := gzip.NewWriter(f) // writes compressed data into f
	h := sha256.New()       // a Writer that calculates a hash

	// data flows: src → (copy into hash) → gzip → file
	if _, err := io.Copy(zw, io.TeeReader(src, h)); err != nil {
		return "", err
	}
	if err := zw.Close(); err != nil { // finish the gzip stream
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

func main() {
	sum, err := saveCompressed(strings.NewReader(strings.Repeat("log line\n", 1000)), "logs.gz")
	fmt.Println(sum[:16], err)
}
```

The same `saveCompressed` works if `src` is a file, a network connection, or an uploaded file in an HTTP request.

### Writing your own stream

Make a Reader that turns everything uppercase:

```go
type upperReader struct{ src io.Reader }

func (u upperReader) Read(p []byte) (int, error) {
	n, err := u.src.Read(p)
	copy(p[:n], bytes.ToUpper(p[:n]))
	return n, err
}

// io.Copy(os.Stdout, upperReader{strings.NewReader("hello")}) prints HELLO
```

A Reader that counts bytes (useful for upload progress):

```go
type countingReader struct {
	src   io.Reader
	total int64
}

func (c *countingReader) Read(p []byte) (int, error) {
	n, err := c.src.Read(p)
	c.total += int64(n)
	return n, err
}
```

### `io.Pipe`: connect a writer and a reader running at the same time

Some code wants to *write* (a JSON encoder), and some code wants to *read* (an HTTP upload). `io.Pipe` connects
them with no big buffer in between. One side runs in a goroutine (Chapter 08 explains goroutines):

```go
pr, pw := io.Pipe()
go func() {
	defer pw.Close()
	for i := range 3 {
		fmt.Fprintf(pw, "record %d\n", i) // producer writes
	}
}()
io.Copy(os.Stdout, pr) // consumer reads as data is produced
```

---

## 7. Serialization: turning data into bytes (and back)

**Serialization** converts in-memory data (structs) into bytes to store in a file or send over a network.
**Deserialization** is the reverse.

### JSON (the most common)

```go
package main

import (
	"encoding/json"
	"fmt"
)

type User struct {
	ID       int      `json:"id"` // the field is called "id" in JSON
	Name     string   `json:"name"`
	Email    string   `json:"email,omitempty"` // leave out when empty
	Password string   `json:"-"`               // NEVER include in JSON
	Tags     []string `json:"tags"`
}

func main() {
	u := User{ID: 1, Name: "Asha", Password: "secret", Tags: []string{"admin"}}

	b, _ := json.Marshal(u) // struct → JSON bytes
	fmt.Println(string(b))  // {"id":1,"name":"Asha","tags":["admin"]}

	var back User
	err := json.Unmarshal([]byte(`{"id":2,"name":"Ravi"}`), &back) // JSON → struct (note the &)
	fmt.Println(back.Name, err)                                    // Ravi <nil>
}
```

The text in backticks after each field (`` `json:"id"` ``) is a **struct tag**: extra information that the JSON
library reads. Chapter 16 explains how.

JSON rules to remember:
- Only **Capitalized** (exported) fields are included.
- Unknown JSON fields are ignored by default.
- A JSON number decoded into `any` becomes `float64` (large IDs may lose precision); decode into typed structs.

### Streaming JSON for big data ⭐

`json.Marshal`/`Unmarshal` need everything in memory. For streams use **Encoder/Decoder**:

```go
// Write one JSON object per line ("NDJSON") — great for logs and exports
enc := json.NewEncoder(os.Stdout)
enc.Encode(User{ID: 1, Name: "Asha"})
enc.Encode(User{ID: 2, Name: "Ravi"})

// Read a HUGE JSON array one element at a time: [ {...}, {...}, ... millions ... ]
func readUsers(r io.Reader, handle func(User)) error {
	dec := json.NewDecoder(r)
	if _, err := dec.Token(); err != nil { // read the opening [
		return err
	}
	for dec.More() { // while there are more elements
		var u User
		if err := dec.Decode(&u); err != nil {
			return err
		}
		handle(u) // process one, then forget it
	}
	_, err := dec.Token() // read the closing ]
	return err
}
```

Memory stays tiny even for a 20 GB file.

### Hiding sensitive fields

```go
type Card struct{ Number string }

// MarshalJSON lets a type decide how it appears in JSON
func (c Card) MarshalJSON() ([]byte, error) {
	last4 := c.Number[len(c.Number)-4:]
	return json.Marshal(map[string]string{"number": "**** **** **** " + last4})
}
```

### CSV

```go
r := csv.NewReader(f)
header, _ := r.Read()
for lineNo := 2; ; lineNo++ {
	row, err := r.Read() // one row at a time: streaming
	if err == io.EOF {
		break
	}
	if err != nil {
		log.Printf("line %d: %v (skipped)", lineNo, err)
		continue
	}
	_ = header
	_ = row // row is []string, e.g. ["42","Asha","Pune"]
}

w := csv.NewWriter(os.Stdout)
w.Write([]string{"id", "name, with comma"}) // quoting handled for you
w.Flush()
```

### Binary data

```go
// Write fixed-size numbers in a defined byte order (used in network protocols, Chapter 09)
type Header struct {
	Magic   uint32
	Version uint16
	Count   uint16
}
binary.Write(w, binary.BigEndian, Header{0xCAFE, 1, 3})

var h Header
binary.Read(r, binary.BigEndian, &h)
```

### Which format when?

| Format | Use for |
|---|---|
| JSON | APIs, configs, logs: human-readable |
| CSV | spreadsheets, data exports |
| Protobuf | fast, compact service-to-service messages (Chapter 13, gRPC) |
| `encoding/gob` | saving Go data for other Go programs (snapshots) |
| Binary with `encoding/binary` | custom network protocols, file formats |

---

## 8. Writing files safely (atomic write) ⭐

If your program crashes halfway through writing `config.json`, you're left with a broken half-file.
The safe pattern: write to a **temporary file**, flush it to disk, then **rename** it over the old file.
A rename is "atomic": readers see either the old file or the new one, never a mix.

```go
func WriteFileAtomic(path string, data []byte) error {
	tmp, err := os.CreateTemp(filepath.Dir(path), ".tmp-*") // same folder → rename is atomic
	if err != nil {
		return err
	}
	defer os.Remove(tmp.Name()) // clean up if something fails (no-op after a successful rename)

	if _, err := tmp.Write(data); err != nil {
		tmp.Close()
		return err
	}
	if err := tmp.Sync(); err != nil { // force data onto the disk
		tmp.Close()
		return err
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	return os.Rename(tmp.Name(), path)
}
```

### Don't let users escape your folder

If a user asks to download `../../etc/passwd`, naive code serves your system files. Go 1.24+ has `os.Root`, which
refuses any path outside a chosen folder:

```go
root, err := os.OpenRoot("/srv/uploads")
if err != nil {
	return err
}
defer root.Close()
f, err := root.Open(userProvidedName) // error if the path escapes /srv/uploads
```

---

## 9. Big files: advanced techniques

### Search a word in a 50 GB log file

```go
func countMatches(path, word string) (int, error) {
	f, err := os.Open(path)
	if err != nil {
		return 0, err
	}
	defer f.Close()

	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 0, 1<<20), 16<<20)
	needle := []byte(word)
	count := 0
	for sc.Scan() {
		if bytes.Contains(sc.Bytes(), needle) { // Bytes() avoids creating a string per line
			count++
		}
	}
	return count, sc.Err()
}
```

### Read in fixed-size chunks (e.g. upload in 4 MB parts)

```go
buf := make([]byte, 4<<20) // 4 MB
for {
	n, err := io.ReadFull(f, buf)
	if n > 0 {
		uploadPart(buf[:n])
	}
	if err == io.EOF || err == io.ErrUnexpectedEOF { // done (the last chunk may be smaller)
		break
	}
	if err != nil {
		return err
	}
}
```

### Jump to any position (random access)

```go
f.Seek(1024, io.SeekStart)    // move to byte 1024
f.ReadAt(buf, 5000)           // read at offset 5000 without moving (safe from many goroutines)
f.WriteAt(data, 10_000)       // write at an offset (used by parallel downloaders)
section := io.NewSectionReader(f, 1000, 500) // a Reader over just bytes 1000–1499
```

### Process a huge file in parallel

Split the file into N byte ranges and give each range to a goroutine (Chapter 08) using `io.NewSectionReader`.
Each worker must skip the partial first line of its range (it belongs to the previous worker) and finish the last
line past its end. This is how tools process 100 GB logs using all CPU cores.

### Split and rejoin a file

```go
for part := 0; ; part++ {
	out, _ := os.Create(fmt.Sprintf("%s.part%03d", path, part))
	n, err := io.CopyN(out, f, 100<<20) // 100 MB per part
	out.Close()
	if n == 0 {
		os.Remove(out.Name())
	}
	if err == io.EOF {
		break
	}
}
// rejoin: io.Copy(dst, io.MultiReader(part0, part1, part2))
```

### Compression and archives

```go
// gzip
zw := gzip.NewWriter(dst)
io.Copy(zw, src)
zw.Close()

zr, _ := gzip.NewReader(src)
io.Copy(dst, io.LimitReader(zr, 1<<30)) // cap the output: protects against "zip bombs"

// zip several files into one archive
zw2 := zip.NewWriter(dst)
w, _ := zw2.Create("report.csv")
io.Copy(w, reportFile)
zw2.Close()
```

---

## 10. Log files

- **In containers/cloud**: write logs to standard output (`os.Stdout`). The platform collects and rotates them.
- **On servers**: rotate files by size so the disk doesn't fill up. The popular library
  `gopkg.in/natefinch/lumberjack.v2` is an `io.Writer` that rotates automatically:

```go
logger := slog.New(slog.NewJSONHandler(&lumberjack.Logger{
	Filename:   "/var/log/app/app.log",
	MaxSize:    100, // megabytes per file
	MaxBackups: 7,
	Compress:   true,
}, nil))
```

- **Watching files for changes** (e.g. reload config on edit): `github.com/fsnotify/fsnotify`.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| `os.ReadFile` / `io.ReadAll` on huge or untrusted input | stream with `io.Copy`, `bufio.Scanner`, `json.Decoder`; cap with `io.LimitReader` |
| Forgetting `defer f.Close()` | open → check err → defer Close; leaked files eventually crash servers ("too many open files") |
| Forgetting `Flush()` on `bufio.Writer` / `Close()` on gzip | the last data never gets written |
| Using a single `Read` and assuming you got everything | use `io.ReadFull` or `io.Copy` |
| Scanner silently stops on a long line | check `sc.Err()`, raise the limit with `sc.Buffer` |
| Writing config files in place | atomic write (temp + rename) |
| Building paths from user input | `os.Root` / `filepath.IsLocal` |

---

## Practice

1. Count lines, words and characters of a file (like the `wc` tool) using `bufio.Scanner`.
2. Copy a file while printing progress as a percentage (use a counting Reader and `os.Stat` for the size).
3. Read a CSV of `name,score`, skip bad rows, and write the top 3 to `top.json`.
4. Write a function that gzips a file and returns its SHA-256, reading the input only once.
5. Read a big JSON array file with `json.Decoder` and print how many objects have `"status":"failed"`.

<details>
<summary>Solution (1)</summary>

```go
package main

import (
	"bufio"
	"fmt"
	"os"
	"strings"
	"unicode/utf8"
)

func main() {
	f, err := os.Open(os.Args[1])
	if err != nil {
		fmt.Println(err)
		return
	}
	defer f.Close()

	lines, words, chars := 0, 0, 0
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		line := sc.Text()
		lines++
		words += len(strings.Fields(line))
		chars += utf8.RuneCountInString(line) + 1 // +1 for the newline
	}
	fmt.Println(lines, words, chars)
}
```
</details>

---

## Interview check
- What is a stream and why is it essential for large data?
- Explain `io.Reader`'s contract. Can `Read` return data and an error together?
- How would you process a 100 GB file on a machine with 1 GB RAM?
- How do you write a file so a crash never leaves it half-written?
- How do you decode a huge JSON array without loading it all?
- What do `io.TeeReader`, `io.MultiWriter` and `io.Pipe` do?
