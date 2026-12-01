// AI-assisted: Author base PS/2 keyboard driver; AI added CTRL tracking, Ctrl+L (0x0C),
// kb_drain(), and the raw Set-1 scancode ring buffer.

use crate::port::inb;

// Decoded ASCII ring buffer (255 usable slots; drops bytes when full).
const BUFFER_SIZE: usize = 256;
static mut KB_BUFFER: [u8; BUFFER_SIZE] = [0; BUFFER_SIZE];
static mut HEAD: usize = 0;
static mut TAIL: usize = 0;

// Raw PS/2 Set-1 scancode ring buffer (used by games/apps needing key-up events).
static mut RAW_BUFFER: [u8; BUFFER_SIZE] = [0; BUFFER_SIZE];
static mut RAW_HEAD: usize = 0;
static mut RAW_TAIL: usize = 0;

// Live modifier key state.
static mut SHIFT: bool = false;
static mut CTRL: bool = false;
static mut CAPS: bool = false;

// US QWERTY Set-1 make scancode -> unshifted ASCII lookup table.
static SCAN_NORMAL: [u8; 128] = [
    0,   27,  b'1', b'2', b'3', b'4', b'5', b'6', b'7', b'8', b'9', b'0', b'-', b'=', 8,
    b'\t', b'q', b'w', b'e', b'r', b't', b'y', b'u', b'i', b'o', b'p', b'[', b']', b'\n',
    0,   b'a', b's', b'd', b'f', b'g', b'h', b'j', b'k', b'l', b';', b'\'', b'`',
    0,   b'\\', b'z', b'x', b'c', b'v', b'b', b'n', b'm', b',', b'.', b'/', 0,
    b'*', 0,   b' ', 0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
];

// US QWERTY Set-1 make scancode -> shifted ASCII lookup table.
static SCAN_SHIFT: [u8; 128] = [
    0,   27,  b'!', b'@', b'#', b'$', b'%', b'^', b'&', b'*', b'(', b')', b'_', b'+', 8,
    b'\t', b'Q', b'W', b'E', b'R', b'T', b'Y', b'U', b'I', b'O', b'P', b'{', b'}', b'\n',
    0,   b'A', b'S', b'D', b'F', b'G', b'H', b'J', b'K', b'L', b':', b'"', b'~',
    0,   b'|', b'Z', b'X', b'C', b'V', b'B', b'N', b'M', b'<', b'>', b'?', 0,
    b'*', 0,   b' ', 0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
    0,   0,   0,   0,   0,   0,   0,   0,   0,   0,
];

// Enqueue one decoded byte into KB_BUFFER if space is available.
fn push_char(c: u8) {
    unsafe {
        let next = (HEAD + 1) % BUFFER_SIZE;
        if next != TAIL {
            if let Some(slot) = KB_BUFFER.get_mut(HEAD) {
                *slot = c;
            }
            HEAD = next;
        }
    }
}

// Pop the next decoded ASCII byte from KB_BUFFER, or -1 if empty.
#[no_mangle]
pub extern "C" fn kb_getchar() -> i32 {
    unsafe {
        if TAIL == HEAD {
            -1
        } else {
            let c = match KB_BUFFER.get(TAIL) {
                Some(&byte) => byte as i32,
                None => -1,
            };
            TAIL = (TAIL + 1) % BUFFER_SIZE;
            c
        }
    }
}

// Return true if KB_BUFFER contains at least one unread character.
#[no_mangle]
pub extern "C" fn kb_has_char() -> bool {
    unsafe { TAIL != HEAD }
}

// Pop the next raw Set-1 scancode (make or break) from RAW_BUFFER, or -1 if empty.
#[no_mangle]
pub extern "C" fn kb_pop_scancode() -> i32 {
    unsafe {
        if RAW_TAIL == RAW_HEAD {
            return -1;
        } else {
            let sc = match RAW_BUFFER.get(RAW_TAIL) {
                Some(&b) => b as i32,
                None => -1,
            };
            RAW_TAIL = (RAW_TAIL + 1) % BUFFER_SIZE;
            sc
        }
    }
}

// Clear both software ring buffers and flush any pending bytes from the 8042 controller FIFO.
#[no_mangle]
pub extern "C" fn kb_drain() {
    unsafe {
        HEAD = 0;
        TAIL = 0;
        RAW_HEAD = 0;
        RAW_TAIL = 0;
    }
    // Port 0x64 bit 0 = Output Buffer Full; read port 0x60 until drained.
    while (inb(0x64) & 1) != 0 {
        let _ = inb(0x60);
    }
}

// IRQ1 handler: read one Set-1 scancode from port 0x60, record raw byte, update modifiers, and decode ASCII.
#[no_mangle]
pub extern "C" fn kb_handler() {
    let scancode = inb(0x60);

    // Always push the raw make/break byte before modifier filtering.
    unsafe {
        let next_raw = (RAW_HEAD + 1) % BUFFER_SIZE;
        if next_raw != RAW_TAIL {
            if let Some(slot) = RAW_BUFFER.get_mut(RAW_HEAD) {
                *slot = scancode;
            }
            RAW_HEAD = next_raw;
        }
    }

    // Handle modifier release (break) codes: LShift=0xAA, RShift=0xB6, LCtrl=0x9D.
    if scancode == 0xAA || scancode == 0xB6 {
        unsafe { SHIFT = false; }
        return;
    }
    if scancode == 0x9D {
        unsafe { CTRL = false; }
        return;
    }
    // Ignore all other key-release (bit 7 set) scancodes for ASCII decoding.
    if scancode & 0x80 != 0 {
        return;
    }

    // Handle modifier press (make) codes: LShift=0x2A, RShift=0x36, LCtrl=0x1D, CapsLock=0x3A.
    if scancode == 0x2A || scancode == 0x36 {
        unsafe { SHIFT = true; }
        return;
    }
    if scancode == 0x1D {
        unsafe { CTRL = true; }
        return;
    }
    if scancode == 0x3A {
        unsafe { CAPS = !CAPS; }
        return;
    }

    if unsafe { CTRL } && scancode == 0x26 {
        push_char(0x0C); // Ctrl+L
        return;
    }

    let code = (scancode & 0x7F) as usize;

    let table = unsafe {
        if SHIFT { &SCAN_SHIFT } else { &SCAN_NORMAL }
    };

    let mut ch = match table.get(code) {
        Some(&c) if c != 0 => c,
        _ => return,
    };

    // Invert letter case when CapsLock is active.
    unsafe {
        if CAPS {
            if ch >= b'a' && ch <= b'z' { ch -= 32; }
            else if ch >= b'A' && ch <= b'Z' { ch += 32; }
        }
    }

    push_char(ch);
}
