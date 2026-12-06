#include "../../vfl-vsvfl/vsvfl.c"
#include "check.h"

static vfl_vsvfl_context_t context;
static uint8_t bitmap[6], page_data[2048], spare_data[64];
static uint16_t blocks[1];
static int invalid_translation;
static unsigned int erases, writes;

void bufferPrintf(const char *format, ...) {(void)format;}
void system_panic(const char *format, ...)
{
	(void)format;
	__builtin_trap();
}

error_t nand_device_read_single_page(nand_device_t *dev, uint32_t ce, uint32_t block,
		uint32_t page, uint8_t *out, uint8_t *spare, uint32_t disable_aes)
{
	(void)dev; (void)ce; (void)block; (void)page; (void)out; (void)spare; (void)disable_aes;
	__builtin_trap();
}

error_t nand_device_write_single_page(nand_device_t *dev, uint32_t ce, uint32_t block,
		uint32_t page, uint8_t *source, uint8_t *spare)
{
	(void)dev; (void)ce; (void)block; (void)page; (void)source; (void)spare;
	writes++;
	return EIO;
}

error_t nand_device_erase_single_block(nand_device_t *dev, uint32_t ce, uint32_t block)
{
	(void)dev; (void)ce; (void)block;
	erases++;
	return EIO;
}

static void mock_translate(vfl_vsvfl_device_t *dev, uint32_t bank, uint32_t page,
		uint32_t *ce, uint32_t *output)
{
	*ce = bank;
	*output = invalid_translation && page >= 48 ? 2 * dev->geometry.blocks_per_ce : page;
}

static void setup(vfl_vsvfl_device_t *dev)
{
	memset(dev, 0, sizeof(*dev));
	memset(&context, 0, sizeof(context));
	memset(bitmap, 0xff, sizeof(bitmap));
	bitmap[0] = 0x52;
	bitmap[5] = 0x25;
	dev->contexts = &context;
	dev->bbt[0] = bitmap + 1;
	dev->geometry.num_ce = 1;
	dev->geometry.banks_per_ce = 1;
	dev->geometry.banks_total = 1;
	dev->geometry.blocks_per_bank_vfl = 32;
	dev->geometry.blocks_per_bank = 32;
	dev->geometry.blocks_per_ce = 32;
	dev->geometry.pages_per_block = 2;
	dev->geometry.bank_address_space = 32;
	dev->geometry.bytes_per_page = sizeof(page_data);
	dev->geometry.bytes_per_spare = sizeof(spare_data);
	dev->blockBuffer = blocks;
	dev->virtual_to_physical = mock_translate;
	dev->physical_to_virtual = mock_translate;
	context.reserved_block_pool_start = 24;
	for(unsigned int i = 0; i < 8; i++)
		context.reserved_block_pool_map[i] = VSVFL_POOL_FREE;
	invalid_translation = 0;
	vfl_gen_checksum(dev, 0);
}

int main(void)
{
	vfl_vsvfl_device_t dev;
	uint32_t mapped;
	setup(&dev);
	CHECK(vsvfl_replace_bad_block(&dev, 0, 10) == SUCCESS);
	CHECK(bitmap[2] == 0xfb && bitmap[4] == 0xff);
	CHECK(remap_block(&dev, 0, 10, &mapped) == SUCCESS && mapped == 24);
	CHECK(vsvfl_replace_bad_block(&dev, 0, 10) == SUCCESS);
	CHECK(bitmap[4] == 0xfe && bitmap[0] == 0x52 && bitmap[5] == 0x25);
	CHECK(context.reserved_block_pool_map[0] == VSVFL_POOL_BAD);
	CHECK(remap_block(&dev, 0, 10, &mapped) == SUCCESS && mapped == 25);

	setup(&dev);
	invalid_translation = 1;
	CHECK(vsvfl_replace_bad_block(&dev, 0, 10) == EINVAL);
	CHECK(context.reserved_block_pool_map[0] == VSVFL_POOL_FREE && bitmap[2] == 0xff);
	CHECK(vsvfl_replace_bad_block(&dev, 1, 10) == EINVAL);
	CHECK(vsvfl_replace_bad_block(&dev, 0, 32) == EINVAL);

	setup(&dev);
	for(unsigned int i = 0; i < 8; i++)
		context.reserved_block_pool_map[i] = VSVFL_POOL_BAD;
	context.scrub_list[0] = 10;
	context.scrub_list_length = 1;
	vfl_gen_checksum(&dev, 0);
	CHECK(vfl_vsvfl_erase_single_block(&dev.vfl, 10, 1) == ENOMEM);
	CHECK(erases == 0 && writes == 0 && context.scrub_list_length == 1 && bitmap[2] == 0xff);
	context.scrub_list_length = 0;
	vfl_gen_checksum(&dev, 0);
	CHECK(vfl_vsvfl_erase_single_block(&dev.vfl, 10, 1) == ENOMEM);
	CHECK(erases == 1 && writes == 0 && context.bad_block_count == 0 && bitmap[2] == 0xff);
	return 0;
}
