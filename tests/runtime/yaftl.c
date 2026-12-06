#define free mock_free
#include "../../ftl-yaftl/yaftl.c"
#undef free

#include "check.h"

FTLStats sFTLStats;
YAFTLInfo sInfo;
YAFTLGeometry sGeometry;
YAFTLStats sStats;
vfl_device_t *vfl;

static vfl_device_t backend;
static BlockStruct blocks[8];
static SpareData spare;
static unsigned char page_buffer[4096] __attribute__((aligned(8)));
static unsigned int writes, publications, retired, releases;
static int fail_write, fail_publish, fail_erase;

void *yaftl_alloc(size_t size)
{
	return size <= sizeof(page_buffer) ? page_buffer : NULL;
}

void mock_free(void *memory)
{
	if(memory != page_buffer)
		__builtin_trap();
	releases++;
}

static void **mock_stats(vfl_device_t *device, uint32_t *size)
{
	(void)device;
	static void *dummy;
	*size = 0;
	return &dummy;
}

void YAFTL_setupCleanSpare(SpareData *buffer)
{
	memset(buffer, 0, sizeof(*buffer));
}

error_t YAFTL_writeIndexTOC(void)
{
	return SUCCESS;
}

uint32_t YAFTL_writePage(uint32_t page, uint8_t *data, SpareData *metadata)
{
	(void)data;
	(void)metadata;
	if(page < 3 * sGeometry.pagesPerSublk || publications)
		__builtin_trap();
	writes++;
	return fail_write ? EIO : SUCCESS;
}

error_t vfl_write_context(vfl_device_t *device, uint16_t *controls)
{
	(void)device;
	if(!writes || retired || controls[0] != 3 || controls[1] != 4 || controls[2] != 5)
		__builtin_trap();
	publications++;
	return fail_publish ? EIO : SUCCESS;
}

error_t vfl_erase_single_block(vfl_device_t *device, uint32_t block, int replace)
{
	(void)device;
	(void)replace;
	if(block >= 3 || publications != 1 || fail_publish)
		__builtin_trap();
	retired++;
	return fail_erase ? EIO : SUCCESS;
}

static void setup(void)
{
	memset(&sInfo, 0, sizeof(sInfo));
	memset(&sGeometry, 0, sizeof(sGeometry));
	memset(blocks, 0, sizeof(blocks));
	backend.get_stats = mock_stats;
	vfl = &backend;
	sInfo.blockArray = blocks;
	sInfo.spareBuffer8 = &spare;
	sInfo.ftlCxtPage = 7;
	sGeometry.numBlocks = ARRAY_SIZE(blocks);
	sGeometry.pagesPerSublk = 64;
	sGeometry.bytesPerPage = 2048;
	sInfo.blockStats.numAvailable = 3;
	for(unsigned int block = 0; block < 3; block++) {
		sInfo.FTLCtrlBlock[block] = block;
		blocks[block].status = block ? BLOCKSTATUS_FTLCTRL : BLOCKSTATUS_FTLCTRL_SEL;
		blocks[block].eraseCount = 100;
		blocks[block + 3].status = BLOCKSTATUS_FREE;
	}
	writes = publications = retired = releases = 0;
	fail_write = fail_publish = fail_erase = 0;
}

int main(void)
{
	Boolean rotated;
	setup();
	blocks[5].status = BLOCKSTATUS_ALLOCATED;
	CHECK(rotate_control_blocks(&rotated) == SUCCESS && !rotated);
	CHECK(!writes && !publications && !retired && blocks[3].status == BLOCKSTATUS_FREE);

	setup();
	fail_write = 1;
	CHECK(rotate_control_blocks(&rotated) == EIO && !rotated);
	CHECK(writes == 1 && !publications && !retired && releases == 1 && sInfo.FTLCtrlBlock[0] == 0);

	setup();
	fail_publish = 1;
	CHECK(rotate_control_blocks(&rotated) == EIO && !rotated);
	CHECK(publications == 1 && !retired && releases == 1 && sInfo.FTLCtrlBlock[0] == 0);
	CHECK(sInfo.ftlCxtPage == 7 && blocks[3].status == BLOCKSTATUS_FTLCTRL_SEL);

	setup();
	fail_erase = 1;
	CHECK(rotate_control_blocks(&rotated) == EIO && !rotated);
	CHECK(retired == 1 && blocks[0].status == BLOCKSTATUS_FTLCTRL_SEL && sInfo.FTLCtrlBlock[0] == 3);

	setup();
	CHECK(rotate_control_blocks(&rotated) == SUCCESS && rotated);
	CHECK(publications == 1 && retired == 3 && releases == 1);
	CHECK(blocks[0].status == BLOCKSTATUS_FREE && blocks[2].status == BLOCKSTATUS_FREE);
	CHECK(sInfo.FTLCtrlBlock[0] == 3 && sInfo.FTLCtrlBlock[2] == 5 && sInfo.ftlCxtPage == 192);
	return 0;
}
