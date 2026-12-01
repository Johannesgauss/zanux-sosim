/* AI-generated: internal FAT32 geometry and helper declarations shared between fat32.c and fat32_write.c. */

#ifndef FS_FAT32_INTERNAL_H
#define FS_FAT32_INTERNAL_H

#include "fs_macros.h"
#include "fat32.h"

#define FAT32_LFN_MARKER 0x0F /* Long File Name attribute mask (RO|HID|SYS|VOL). */
#define FAT32_EOC 0x0FFFFFF8  /* End-of-chain threshold for 28-bit FAT32 entries. */
#define FAT32_ENTRIES_PER_SECTOR (SECTOR_SIZE / sizeof(uint32_t))

/* Snapshot of mounted FAT32 volume geometry exposed to the isolated write module. */
struct fat32_geom {
	uint32_t fat_first_lba;
	uint32_t sectors_per_fat;
	uint32_t root_cluster;
	uint8_t fat_num;
	uint8_t sectors_per_cluster;
};

/* Internal helpers implemented in fat32.c and consumed by fat32_write.c. */
struct fat32_geom fat32_get_geom(void);
uint32_t fat32_cluster_to_lba(uint32_t cluster);
uint32_t fat32_next_cluster(uint32_t cluster);
void fat32_invalidate_fat_cache(void);

#endif // FS_FAT32_INTERNAL_H
