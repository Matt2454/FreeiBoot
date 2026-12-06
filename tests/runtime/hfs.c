#define malloc mock_malloc
#define free mock_free
#include "../../hfs/catalog.c"
#undef malloc
#undef free

#include "check.h"

static HFSPlusCatalogKey storage;
static uint8_t disk[sizeof(storage)];
static size_t available;
static unsigned int allocations, frees, reads;
static int fail_alloc;

__attribute__((noipa)) void *mock_malloc(size_t size)
{
	if(fail_alloc)
		return NULL;
	if(size != sizeof(storage))
		__builtin_trap();
	allocations++;
	return &storage;
}

void mock_free(void *memory)
{
	if(memory != &storage)
		__builtin_trap();
	frees++;
}

static int read_key(io_func *io, off_t offset, size_t size, void *out)
{
	(void)io;
	reads++;
	if(offset > available || size > available - offset)
		return FALSE;
	memcpy(out, disk + offset, size);
	return TRUE;
}

static void lengths(uint16_t declared, uint16_t name)
{
	disk[0] = declared >> 8;
	disk[1] = declared;
	disk[6] = name >> 8;
	disk[7] = name;
}

int main(void)
{
	io_func io = {.read = read_key};
	available = sizeof(disk);
	lengths(6, 0);
	CHECK(catalogKeyRead(0, &io) == (BTKey *)&storage);
	CHECK(reads == 1);
	mock_free(&storage);

	lengths(8, 1);
	disk[9] = '/';
	CHECK(catalogKeyRead(0, &io) == (BTKey *)&storage);
	CHECK(storage.nodeName.length == 1 && storage.nodeName.unicode[0] == ':');
	mock_free(&storage);

	lengths(516, 255);
	CHECK(catalogKeyRead(0, &io) == (BTKey *)&storage);
	mock_free(&storage);

	lengths(516, 256);
	CHECK(catalogKeyRead(0, &io) == NULL);
	lengths(6, 1);
	CHECK(catalogKeyRead(0, &io) == NULL);
	lengths(518, 1);
	CHECK(catalogKeyRead(0, &io) == NULL);
	lengths(8, 1);
	available = 9;
	CHECK(catalogKeyRead(0, &io) == NULL);
	available = 7;
	CHECK(catalogKeyRead(0, &io) == NULL);
	fail_alloc = 1;
	unsigned int previous_reads = reads;
	CHECK(catalogKeyRead(0, &io) == NULL);
	CHECK(catalogKeyRead((off_t)-1, &io) == NULL);
	CHECK(reads == previous_reads && allocations == frees);
	return 0;
}
