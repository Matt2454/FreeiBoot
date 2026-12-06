#include <stddef.h>

void *malloc(size_t size);
void free(void *memory);

#define malloc mock_malloc
#define free mock_free
#include "../../bdev.c"
#undef malloc
#undef free

#include "check.h"

static unsigned int allocated, freed;
static int fail_alloc;

void *mock_malloc(size_t size)
{
	if(fail_alloc)
		return NULL;
	void *memory = malloc(size);
	if(memory)
		allocated++;
	return memory;
}

void mock_free(void *memory)
{
	if(memory)
		freed++;
	free(memory);
}

void bufferPrintf(const char *format, ...) {(void)format;}
void EnterCriticalSection(void) {}
void LeaveCriticalSection(void) {}
uint32_t crc32(uint32_t *sum, const void *buf, size_t size)
{
	(void)sum;
	(void)buf;
	(void)size;
	__builtin_trap();
}

typedef struct {
	block_device_t dev;
	LwVM disk;
	unsigned int prepares, finishes, seeks;
	int64_t last_offset;
	int fail_read;
} Fixture;

static Fixture *fixture(block_device_t *dev)
{
	return (Fixture *)dev;
}

static error_t mock_prepare(block_device_t *dev)
{
	fixture(dev)->prepares++;
	return SUCCESS;
}

static void mock_finish(block_device_t *dev)
{
	fixture(dev)->finishes++;
}

static error_t mock_seek(block_device_t *dev, seek_mode_t mode, int64_t offset)
{
	if(mode != seek_begin)
		__builtin_trap();
	fixture(dev)->last_offset = offset;
	fixture(dev)->seeks++;
	return SUCCESS;
}

static error_t mock_read(block_device_t *dev, void *target, int size)
{
	if(fixture(dev)->fail_read && size == sizeof(LwVM))
		return EIO;
	if(fixture(dev)->last_offset != 0 || size > (int)sizeof(LwVM))
		__builtin_trap();
	memcpy(target, &fixture(dev)->disk, size);
	return SUCCESS;
}

static int64_t mock_size(block_device_t *dev)
{
	(void)dev;
	return 0x400000;
}

static error_t setup(Fixture *f, unsigned int chunk)
{
	memset(f, 0, sizeof(*f));
	f->dev.prepare = mock_prepare;
	f->dev.finish = mock_finish;
	f->dev.seek = mock_seek;
	f->dev.read = mock_read;
	f->dev.size = mock_size;
	memcpy(f->disk.type, LwVMType, sizeof(LwVMType));
	f->disk.mediaSize = 0x200000;
	f->disk.numPartitions = 12;
	f->disk.partitions[11].end = 512;
	memset(f->disk.chunks, 0xff, sizeof(f->disk.chunks));
	f->disk.chunks[0] = 0xf000;
	f->disk.chunks[chunk] = 11 << 12;
	return block_device_init(&f->dev);
}

static void cleanup(Fixture *f)
{
	block_device_unregister(&f->dev);
	mock_free(f->dev.gpt_records);
}

int main(void)
{
	Fixture first, second;
	CHECK(setup(&first, 1) == SUCCESS && setup(&second, 2) == SUCCESS);

	first.disk.numPartitions = 13;
	CHECK(block_device_setup(&first.dev) == EINVAL);
	first.disk.numPartitions = 12;
	first.disk.mediaSize = 0;
	CHECK(block_device_setup(&first.dev) == EINVAL);
	first.disk.mediaSize = 0x800000;
	CHECK(block_device_setup(&first.dev) == EINVAL);
	first.dev.size = NULL;
	first.disk.mediaSize = 1ULL << 43;
	CHECK(block_device_setup(&first.dev) == EINVAL);
	first.dev.size = mock_size;
	first.disk.mediaSize = 0x200000;
	first.disk.chunks[3] = 11 << 12;
	CHECK(block_device_setup(&first.dev) == EINVAL);
	first.disk.chunks[3] = 0xffff;
	first.fail_read = 1;
	CHECK(block_device_setup(&first.dev) == EIO);
	first.fail_read = 0;
	fail_alloc = 1;
	CHECK(block_device_setup(&first.dev) == ENOMEM);
	fail_alloc = 0;
	CHECK(first.prepares == first.finishes && !first.dev.setup_done && !first.dev.lwvm_chunks);
	CHECK(block_device_setup(&first.dev) == SUCCESS && block_device_setup(&second.dev) == SUCCESS);
	CHECK(block_device_partition_count(&first.dev) == 12);

	block_device_handle_t a = block_device_open(&first.dev, 11);
	block_device_handle_t b = block_device_open(&second.dev, 11);
	CHECK(a && b);
	CHECK(block_device_seek(a, seek_begin, 17) == SUCCESS && first.last_offset == 2048 + 17);
	CHECK(block_device_seek(b, seek_begin, 17) == SUCCESS && second.last_offset == 4096 + 17);
	CHECK(block_device_seek(a, seek_end, -1) == SUCCESS && first.last_offset == 2048 + 511);
	unsigned int before = first.seeks;
	CHECK(block_device_seek(a, seek_begin, -1) == EINVAL);
	CHECK(block_device_seek(a, seek_begin, 2048) == EINVAL);
	CHECK(block_device_seek(a, seek_begin, 0x200000) == EINVAL);
	CHECK(first.seeks == before);
	block_device_close(a);
	block_device_close(b);
	cleanup(&first);
	cleanup(&second);
	CHECK(allocated == freed && first.prepares == first.finishes);
	return 0;
}
