// AI-generated: Primary-bus ATA PIO disk driver (28-bit LBA) using rep insw/outsw.

use crate::port::{inb, outb};

// Primary IDE/ATA channel I/O ports (master drive).
const ATA_PRIMARY_DATA: u16 = 0x1F0;
const ATA_PRIMARY_SECCOUNT: u16 = 0x1F2;
const ATA_PRIMARY_LBA_LO: u16 = 0x1F3;
const ATA_PRIMARY_LBA_MID: u16 = 0x1F4;
const ATA_PRIMARY_LBA_HI: u16 = 0x1F5;
const ATA_PRIMARY_DRIVE: u16 = 0x1F6;
const ATA_PRIMARY_STATUS_CMD: u16 = 0x1F7;

// Status register bitmasks.
const ATA_SR_BSY: u8 = 0x80; // Controller busy
const ATA_SR_DRQ: u8 = 0x08; // Data Request ready for PIO transfer
const ATA_SR_ERR: u8 = 0x01; // Error flag

// ATA PIO command opcodes.
const ATA_CMD_READ_PIO: u8 = 0x20;
const ATA_CMD_WRITE_PIO: u8 = 0x30;
const ATA_CMD_CACHE_FLUSH: u8 = 0xE7;

// Poll the status register until BSY clears, or time out after 100k reads.
#[inline]
fn ata_wait_not_busy() -> bool {
    for _ in 0..100_000 {
        let st = inb(ATA_PRIMARY_STATUS_CMD);
        if (st & ATA_SR_BSY) == 0 {
            return true;
        }
    }
    false
}

// Poll until the drive clears BSY and asserts DRQ (ready for a 512-byte transfer), failing fast on ERR.
#[inline]
fn ata_wait_drq() -> bool {
    for _ in 0..100_000 {
        let st = inb(ATA_PRIMARY_STATUS_CMD);
        if (st & ATA_SR_ERR) != 0 {
            return false;
        }
        if (st & ATA_SR_BSY) == 0 && (st & ATA_SR_DRQ) != 0 {
            return true;
        }
    }
    false
}

// Read `count` 512-byte sectors starting at 28-bit `lba` from the primary master drive via PIO.
#[no_mangle]
pub extern "C" fn ata_read_sectors(lba: u32, count: u8, buf: *mut u8) -> bool {
    if buf.is_null() || count == 0 {
        return false;
    }
    if !ata_wait_not_busy() {
        return false;
    }

    // Select master drive in LBA mode (0xE0) with the top 4 LBA bits, then load sector count & LBA[23:0].
    outb(ATA_PRIMARY_DRIVE, 0xE0 | (((lba >> 24) & 0x0F) as u8));
    outb(ATA_PRIMARY_SECCOUNT, count);
    outb(ATA_PRIMARY_LBA_LO, (lba & 0xFF) as u8);
    outb(ATA_PRIMARY_LBA_MID, ((lba >> 8) & 0xFF) as u8);
    outb(ATA_PRIMARY_LBA_HI, ((lba >> 16) & 0xFF) as u8);
    outb(ATA_PRIMARY_STATUS_CMD, ATA_CMD_READ_PIO);

    // Transfer 256 16-bit words (512 bytes) per sector directly into `dst` (auto-incremented by `rep insw`).
    let mut dst = buf as *mut u16;
    for _ in 0..(count as usize) {
        if !ata_wait_drq() {
            return false;
        }
        unsafe {
            core::arch::asm!(
                "rep insw",
                in("dx") ATA_PRIMARY_DATA,
                inout("rdi") dst,
                inout("rcx") 256usize => _,
                options(nostack, preserves_flags)
            );
        }
    }
    true
}

// Write `count` 512-byte sectors starting at 28-bit `lba` to the primary master drive and flush cache.
#[no_mangle]
pub extern "C" fn ata_write_sectors(lba: u32, count: u8, buf: *const u8) -> bool {
    if buf.is_null() || count == 0 {
        return false;
    }
    if !ata_wait_not_busy() {
        return false;
    }

    // Select master drive in LBA mode (0xE0) with the top 4 LBA bits, then load sector count & LBA[23:0].
    outb(ATA_PRIMARY_DRIVE, 0xE0 | (((lba >> 24) & 0x0F) as u8));
    outb(ATA_PRIMARY_SECCOUNT, count);
    outb(ATA_PRIMARY_LBA_LO, (lba & 0xFF) as u8);
    outb(ATA_PRIMARY_LBA_MID, ((lba >> 8) & 0xFF) as u8);
    outb(ATA_PRIMARY_LBA_HI, ((lba >> 16) & 0xFF) as u8);
    outb(ATA_PRIMARY_STATUS_CMD, ATA_CMD_WRITE_PIO);

    // Transfer 256 16-bit words (512 bytes) per sector from `src` (auto-incremented by `rep outsw`).
    let mut src = buf as *const u16;
    for _ in 0..(count as usize) {
        if !ata_wait_drq() {
            return false;
        }
        unsafe {
            core::arch::asm!(
                "rep outsw",
                in("dx") ATA_PRIMARY_DATA,
                inout("rsi") src,
                inout("rcx") 256usize => _,
                options(nostack, preserves_flags)
            );
        }
    }

    // Flush the drive write cache so data is committed before returning.
    outb(ATA_PRIMARY_STATUS_CMD, ATA_CMD_CACHE_FLUSH);
    ata_wait_not_busy()
}
