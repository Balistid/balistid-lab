// Existing tool: inotifywait (https://github.com/inotify-tools/inotify-tools): not in image v4, which has Go; agent-tripwire watches planted files the same way, not a sandbox's mask.
// Command opens_watch prints one line per inotify IN_OPEN event on each file it is given, with the time it read the
// event, and "ready" once it watches them all. It runs outside every sandbox, as the same user, without root (predictions/decoy-mask.md, question 3).
package main

import (
	"encoding/binary"
	"fmt"
	"os"
	"syscall"
	"time"
)

func main() {
	fd, err := syscall.InotifyInit1(syscall.IN_CLOEXEC)
	check(err)
	names := map[int32]string{}
	for _, p := range os.Args[1:] {
		wd, err := syscall.InotifyAddWatch(fd, p, syscall.IN_OPEN)
		check(err)
		names[int32(wd)] = p
	}
	fmt.Println("ready", len(names))
	buf := make([]byte, 1<<16)
	for {
		n, err := syscall.Read(fd, buf)
		if err == syscall.EINTR {
			continue
		}
		check(err)
		for at := 0; at+syscall.SizeofInotifyEvent <= n; {
			wd := int32(binary.LittleEndian.Uint32(buf[at:]))
			mask := binary.LittleEndian.Uint32(buf[at+4:])
			switch {
			case mask&syscall.IN_Q_OVERFLOW != 0:
				fmt.Println("overflow")
			case mask&syscall.IN_OPEN != 0:
				now := time.Now()
				fmt.Printf("open %d.%06d %s\n", now.Unix(), now.Nanosecond()/1000, names[wd])
			default:
				fmt.Printf("other %#x %s\n", mask, names[wd])
			}
			at += syscall.SizeofInotifyEvent + int(binary.LittleEndian.Uint32(buf[at+12:]))
		}
	}
}

func check(err error) {
	if err != nil {
		fmt.Println("error", err)
		os.Exit(1)
	}
}
