#define memalign mock_memalign
#define free mock_free
#include "../../nand.c"
#undef memalign
#undef free

#include "check.h"

static uint8_t page[64];
static uint8_t dma_buffer[64];
static uint32_t page_size = sizeof(page);
static uint32_t blocks_per_bank = 10;
static unsigned int reads, frees;
static int fail_alloc;

void *mock_memalign(size_t alignment, size_t size)
{
	(void)alignment;
	return !fail_alloc && size == sizeof(dma_buffer) ? dma_buffer : NULL;
}

void mock_free(void *memory)
{
	if(memory != dma_buffer)
		__builtin_trap();
	frees++;
}

error_t device_get_info(device_t *dev, device_info_t item, void *out, size_t size)
{
	(void)dev;
	uint32_t value;
	switch(item) {
	case diBytesPerPage: value = page_size; break;
	case diBlocksPerCE: value = 10; break;
	case diPagesPerBlock: value = 1; break;
	case diBlocksPerBank_dw: value = blocks_per_bank; break;
	case diBankAddressSpace: value = 16; break;
	case diNumCE: value = 1; break;
	default: return EINVAL;
	}
	memcpy(out, &value, size);
	return SUCCESS;
}

static error_t mock_read(nand_device_t *nand, uint32_t ce, uint32_t block, uint32_t index,
		uint8_t *out, uint8_t *spare, uint32_t disable_aes)
{
	(void)nand;
	(void)spare;
	(void)disable_aes;
	if(ce || block != 9 || index)
		__builtin_trap();
	reads++;
	memcpy(out, page, sizeof(page));
	return SUCCESS;
}

int main(void)
{
	static const char signature[] = "NANDDRIVERSIGN\0\0";
	static const char bbt[] = "DEVICEINFOBBT\0\0\0";
	nand_device_t nand = {.read_single_page = mock_read};
	uint8_t output[4] = {0, 0, 0, 0x7f};

	memcpy(page, signature, NAND_SPECIAL_PAGE_SIGNATURE_SIZE);
	page[0x34] = 4;
	memcpy(page + 0x38, "data", 4);
	CHECK(nand_device_read_special_page(&nand, 0, signature, output, 3) == SUCCESS);
	CHECK(!memcmp(output, "dat", 3) && output[3] == 0x7f);
	CHECK(reads == 1 && frees == 1);
	page[15] = 1;
	CHECK(nand_device_read_special_page(&nand, 0, signature, output, 3) == ENOENT);
	memcpy(page, bbt, NAND_SPECIAL_PAGE_SIGNATURE_SIZE);
	CHECK(nand_device_read_special_page(&nand, 0, bbt, NULL, 0) == SUCCESS);
	page[0x34] = 9;
	CHECK(nand_device_read_special_page(&nand, 0, bbt, output, 3) == EIO);
	CHECK(!memcmp(output, "dat", 3));
	CHECK(reads == 4 && frees == 4);

	page_size = 0x37;
	CHECK(nand_device_read_special_page(&nand, 0, bbt, output, 3) == EINVAL);
	page_size = sizeof(page);
	blocks_per_bank = 0;
	CHECK(nand_device_read_special_page(&nand, 0, bbt, output, 3) == EINVAL);
	blocks_per_bank = 10;
	CHECK(nand_device_read_special_page(&nand, 1, bbt, output, 3) == EINVAL);
	fail_alloc = 1;
	CHECK(nand_device_read_special_page(&nand, 0, bbt, output, 3) == ENOMEM);
	CHECK(reads == 4 && frees == 4);
	return 0;
}
