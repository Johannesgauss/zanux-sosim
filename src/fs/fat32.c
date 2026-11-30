#include "drivers/disk/blk.h"
#include "util/panic.h"
#include "mem/kmalloc.h"
#include "util/memory.h"
#include "fs_macros.h"
#include "fat32.h"
#include "fat32_internal.h"

struct fat_bpb {
	uint8_t jmp[3];
	uint8_t oem[8];
	uint16_t bytes_per_sector;
	uint8_t sectors_per_cluster;
	uint16_t reserved_sectors;
	uint8_t fat_num;
	uint16_t root_dir_entry_num;
	uint16_t total_sectors;
	uint8_t media_descriptor_type;
	uint16_t sectors_per_fat;
	uint16_t sectors_per_track;
	uint16_t heads_num;
	uint32_t hidden_sectors_num;
	uint32_t large_sector_count;
} __attribute__((packed));

static struct fat32_volume_id {
	struct fat_bpb bpb;

	uint32_t sectors_per_fat;
	uint16_t flags;
	uint16_t fat_number_version; // high byte is the major version, low byte the minor one
	uint32_t root_cluster;
	uint16_t sector_num_fsinfo;
	uint16_t sector_num_backup_boot_sector;
	uint8_t zeros[12];
	uint8_t drive_num;
	uint8_t nt_flags;
	uint8_t signature;
	uint32_t volume_id_serial_num;
	uint8_t volume_label_string[11];
	uint64_t system_identifier_string; // ALWAYS "FAT32 "
	uint8_t boot_code[420];
	uint8_t bootable_partition_signature[2]; // 0xAA55
} __attribute__((packed)) s_fat32_volume_id;

struct fsinfo {
	uint32_t lead_signature;
	uint8_t reserved[480]; // Do NOT use them! (according to docs)
	uint32_t signature2; // Must be 0x61417272, just...why?
	uint32_t free_cluster_count; // 0xFFFFFFFF = no hint
	uint32_t next_cluster_count; // 0xFFFFFFFF = no hint
	uint8_t reserved2[12];
	uint32_t trail_signature; // 0xAA550000
} __attribute__((packed));

#define CLUSTER_BYTES (s_fat32_volume_id.bpb.sectors_per_cluster * SECTOR_SIZE)

static uint32_t s_fat_first_lba;
static uint32_t s_data_start_cluster_lba;
size_t g_dir_entries_num;

static uint32_t s_fat_cache[FAT32_ENTRIES_PER_SECTOR];
static uint32_t s_fat_cache_lba = 0xFFFFFFFF;

struct fat32_geom fat32_get_geom(void)
{
	return (struct fat32_geom){
		.fat_first_lba = s_fat_first_lba,
		.sectors_per_fat = s_fat32_volume_id.sectors_per_fat,
		.root_cluster = s_fat32_volume_id.root_cluster,
		.fat_num = s_fat32_volume_id.bpb.fat_num,
		.sectors_per_cluster = s_fat32_volume_id.bpb.sectors_per_cluster,
	};
}

void fat32_invalidate_fat_cache(void)
{
	s_fat_cache_lba = 0xFFFFFFFFU;
}

uint32_t fat32_cluster_to_lba(uint32_t cluster)
{
	return s_data_start_cluster_lba + (cluster - 2) * s_fat32_volume_id.bpb.sectors_per_cluster;
}

uint32_t fat32_next_cluster(uint32_t cluster)
{
	uint32_t index = cluster % FAT32_ENTRIES_PER_SECTOR;
	uint32_t fat_lba = s_fat_first_lba + (cluster / FAT32_ENTRIES_PER_SECTOR);
	if (fat_lba != s_fat_cache_lba) {
		if (!blk_read_sectors(fat_lba, 1, (uint8_t *)s_fat_cache))
			panic("COULD NOT READ FAT SECTOR!");
		s_fat_cache_lba = fat_lba;
	}

	// FAT32 is actual 28 bits, the 4 bits remaining are reserved.
	return s_fat_cache[index] & 0x0FFFFFFF;
}

static void *fat32_read_clusters(uint32_t start_cluster, size_t clusters_num)
{
	void *buf = kmalloc(clusters_num * CLUSTER_BYTES);
	uint8_t *dst = (uint8_t *)buf;
	uint32_t current_cluster = start_cluster;

	for (size_t c = 0; c < clusters_num && current_cluster >= 2 && current_cluster < FAT32_EOC; c++) {
		if (!blk_read_sectors(fat32_cluster_to_lba(current_cluster), s_fat32_volume_id.bpb.sectors_per_cluster, dst))
			panic("FILE COULD NOT BE READ");
		dst += CLUSTER_BYTES;
		current_cluster = fat32_next_cluster(current_cluster);
	}

	return buf;
}

// struct gpt_partition_entry fat_partition = gpt_partition_get(guid);
status_t fat32_init(uint64_t start_lba)
{
	if (!blk_read_sectors(start_lba, 1, (uint8_t *)&s_fat32_volume_id))
		return STATUS_ERR_IO;

	if (s_fat32_volume_id.bootable_partition_signature[0] != 0x55 || s_fat32_volume_id.bootable_partition_signature[1] != 0xAA)
		return STATUS_ERR_INVALID;
		//panic("FAT32: CORRUPTED SIGNATURE");

	s_fat_first_lba = start_lba + s_fat32_volume_id.bpb.reserved_sectors;
	s_data_start_cluster_lba = s_fat_first_lba + s_fat32_volume_id.bpb.fat_num * s_fat32_volume_id.sectors_per_fat;
	g_dir_entries_num = CLUSTER_BYTES / sizeof(struct fat32_dir_entry);

	return STATUS_OK;
}

struct fat32_dir_entry *fat32_open_dir(uint32_t cluster)
{
	return (struct fat32_dir_entry *)fat32_read_clusters(cluster, 1);
}

struct fat32_dir_entry *fat32_open_root_dir(void)
{
	return fat32_open_dir(s_fat32_volume_id.root_cluster);
}

void fat32_close_dir(struct fat32_dir_entry *dir)
{
	kfree(dir);
}

void fat32_close_file(struct file file)
{
	kfree(file.mptr);
}

static inline struct fat32_dir_entry *fat32_find_entry(struct fat32_dir_entry *dir, char filename[FAT32_FILENAME_SIZE])
{
	struct fat32_dir_entry *file_entry = dir;
	// file_entry->filename[0] == 0 basically means "no more entries after here"
	for (size_t i = 0; i < g_dir_entries_num && file_entry->filename[0] != 0; i++, file_entry++) {
		// 0xE5 = deleted entry
		// Basically, MS, to support longer file names, put long filenames by placing extra 32-bytses entries
		// right before the 8.3 entry, with the invalid attr = 0x0F (READ_ONLY | HIDDEN | SYSTEM | VOLUME_ID)
		if (file_entry->filename[0] == 0xE5 || (file_entry->attr & FAT32_LFN_MARKER) == FAT32_LFN_MARKER)
			continue;
		if (!memcmp(file_entry->filename, filename, FAT32_FILENAME_SIZE))
			goto FOUND;
	}
	//panic("FILE NOT FOUND!");
	return NULL;
FOUND:;
	return file_entry;
}

int64_t fat32_file_size(struct fat32_dir_entry *dir, char filename[FAT32_FILENAME_SIZE])
{
	struct fat32_dir_entry *file_entry = fat32_find_entry(dir, filename);
	if (file_entry == NULL)
		return -1;
	else
		return file_entry->size;
}

status_t fat32_read_file(struct fat32_dir_entry *dir, char filename[FAT32_FILENAME_SIZE], struct file *file)
{
	struct fat32_dir_entry *file_entry = fat32_find_entry(dir, filename);
	if (file_entry == NULL)
		return STATUS_ERR_NOT_FOUND;

	uint32_t cluster = ((uint32_t)file_entry->cluster_high << 16) | file_entry->cluster_low;

	file->start_cluster = cluster;
	file->size = file_entry->size;
	if (file->size == 0) {
		file->mptr = NULL;
		goto END;
	}
	if (cluster < 2)
		//panic("INVALID CLUSTER");
		return STATUS_ERR_INVALID;

	size_t clusters_num = (file->size + CLUSTER_BYTES - 1) / CLUSTER_BYTES;
	file->mptr = fat32_read_clusters(cluster, clusters_num);
END:;
	return STATUS_OK;
}
