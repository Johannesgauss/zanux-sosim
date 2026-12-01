// AI-generated: Polling 16550/8250 UART COM1 serial output driver (port 0x3F8).

use crate::port::{inb, outb};

// COM1 base I/O port (offset +0 = Transmit Holding Register, +5 = Line Status Register).
const COM1_PORT: u16 = 0x3F8;

// Transmit one byte over COM1, polling LSR bit 5 (THRE = 0x20) and expanding '\n' to "\r\n".
#[no_mangle]
pub extern "C" fn serial_putc(c: u8) {
    if c == b'\n' {
        while (inb(COM1_PORT + 5) & 0x20) == 0 {}
        outb(COM1_PORT, b'\r');
    }
    while (inb(COM1_PORT + 5) & 0x20) == 0 {}
    outb(COM1_PORT, c);
}

// Transmit a NUL-terminated C string over COM1 (no-op if null).
#[no_mangle]
pub extern "C" fn serial_puts(s: *const u8) {
    if s.is_null() {
        return;
    }
    let mut i = 0usize;
    unsafe {
        loop {
            let ch = core::ptr::read_volatile(s.add(i));
            if ch == 0 {
                break;
            }
            serial_putc(ch);
            i += 1;
        }
    }
}
