#include "mem/pmm.h"
#include "vmm.h"
#include <stdint.h>
#include "util/memory.h"
#include "util/alias.h"

virt_array g_kernel_pgd;
static inline virt_array get_cr3()
{
	virt_t cr3_virt;
	asm volatile ("mov %%cr3, %0;" : "=r"(cr3_virt) ::);

	return cr3_virt;
}

static inline void set_cr3(virt_array cr3_virt)
{
	asm volatile ("mov %0, %%cr3;" :: "r"(cr3_virt) : "memory");
}

static inline void pgtotable(virt_t page)
{
	memset(page, 0, PAGE_SIZE);
}

// page global dir, linux kernel's name for it
void vmm_map(virt_array pgd, virt_t addr, ushort flags)
{
	// 9 9 9 9 12 = 48
	phy_t pml4_offset = (phy_t) ((uint64_t)addr >> (9 + 9 + 9 + 12) & 0x1FF);
	phy_t pdpt_offset = (phy_t) ((uint64_t)addr >> (9 + 9 + 12)) & 0x1FF;
	phy_t pd_offset = (phy_t) ((uint64_t)addr >> (9 + 12)) & 0x1FF;
	phy_t pt_offset = (phy_t) ((uint64_t)addr >> 12) & 0x1FF;

	virt_array pdpt;
	virt_array pd;
	virt_array pt;
	virt_array page;

// TODO: Of course, it's not a great idea all pages having US bit on. Change it later!
	if (!(pgd[pml4_offset] & SET_P)) {
		virt_t new_page = pmm_alloc();
		pgtotable(new_page);
		pgd[pml4_offset] = virt_to_phy(new_page) | SET_P | SET_RW | (flags & SET_US);
	}
	pdpt = phy_to_virt((pgd[pml4_offset] & GET_PHY_ADDR));
	if (!(pdpt[pdpt_offset] & SET_P)) {
		virt_t new_page = pmm_alloc();
		pgtotable(new_page);
		pdpt[pdpt_offset] = virt_to_phy(new_page) | SET_P | SET_RW | (flags & SET_US);
	}
	pd = phy_to_virt((pdpt[pdpt_offset] & GET_PHY_ADDR));
	if (!(pd[pd_offset] & SET_P)) {
		virt_t new_page = pmm_alloc();
		pgtotable(new_page);
		pd[pd_offset] = virt_to_phy(new_page) | SET_P | SET_RW | (flags & SET_US);
	}
	pt = phy_to_virt((pd[pd_offset] & GET_PHY_ADDR));
	if (!(pt[pt_offset] & SET_P)) {
		virt_t new_page = pmm_alloc();
		pgtotable(new_page);
		pt[pt_offset] = virt_to_phy(new_page) | SET_P | SET_RW | flags;
	}
	//page = phy_to_virt((pt[pt_offset] & GET_PHY_ADDR));
}

// was_todo: copy the cr3 to a new one instead
// Update: done
bool vmm_init()
{
	phy_t cr3;
	asm volatile ("mov %%cr3, %0;" : "=r"(cr3) ::);
	virt_array pml4_old = phy_to_virt((phy_t) cr3 & GET_PHY_ADDR);
	virt_array pgd = pmm_alloc();

	for (int i = 256; i < 512; i++) {
		if (pml4_old[i] & SET_P)
			pgd[i] = pml4_old[i];
	}
	asm volatile ("mov %0, %%cr3;" :: "r"(virt_to_phy(pgd)) : "memory");
	pmm_free(pml4_old);

	// TODO: tmp
	g_kernel_pgd = pgd;

	return true;
}

// TODO a better vmm_free
void vmm_free(virt_t addr, virt_array pgd)
{
	// 9 9 9 9 12 = 48
	phy_t pml4_offset = (phy_t) ((uint64_t)addr >> (9 + 9 + 9 + 12) & 0x1FF);
	phy_t pdpt_offset = (phy_t) ((uint64_t)addr >> (9 + 9 + 12)) & 0x1FF;
	phy_t pd_offset = (phy_t) ((uint64_t)addr >> (9 + 12)) & 0x1FF;
	phy_t pt_offset = (phy_t) ((uint64_t)addr >> 12) & 0x1FF;

	virt_array pdpt;
	virt_array pd;
	virt_array pt;
	virt_array page;

	if (!(pgd[pml4_offset] & SET_P)) goto PANIC;
	pdpt = phy_to_virt((pgd[pml4_offset] & GET_PHY_ADDR));

	if (!(pdpt[pdpt_offset] & SET_P)) goto PANIC;
	pd = phy_to_virt((pdpt[pdpt_offset] & GET_PHY_ADDR));

	if (!(pd[pd_offset] & SET_P)) goto PANIC;
	pt = phy_to_virt((pd[pd_offset] & GET_PHY_ADDR));

	if (!(pt[pt_offset] & SET_P)) goto PANIC;
	pmm_free(phy_to_virt(pt[pt_offset] & GET_PHY_ADDR));

	pt[pt_offset] = 0;
	asm volatile ("invlpg (\%0);" :: "r"(addr) : "memory");

	return;
PANIC:
	panic("[ FATAL ] ATTEMPT TO FREE A NON ALLOCATED PAGE!");
}
