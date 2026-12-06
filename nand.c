/*
 * nand.c - OpeniBoot Menu
 *
 * Copyright 2010 iDroid Project
 *
 * This file is part of iDroid. An android distribution for Apple products.
 * For more information, please visit http://www.idroidproject.org/.
 *
 * This program is free software; you can redistribute it and/or
 * modify it under the terms of the GNU General Public License
 * as published by the Free Software Foundation; either version 3
 * of the License, or (at your option) any later version.
 * 
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 * 
 * You should have received a copy of the GNU General Public License
 * along with this program; if not, write to the Free Software
 * Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301, USA.
 */

#include "nand.h"
#include "hardware/platform.h"
#include "util.h"

void nand_device_init(nand_device_t *_nand)
{
	memset(_nand, 0, sizeof(*_nand));

	device_init(&_nand->device);
	_nand->device.fourcc = FOURCC('N', 'A', 'N', 'D');
        _nand->device.name = "NAND";

	device_register(&_nand->device);
}

void nand_device_cleanup(nand_device_t *_nand)
{
}

error_t nand_device_register(nand_device_t *_nand)
{
	error_t ret = device_register(&_nand->device);
	if(FAILED(ret))
		return ret;

	return SUCCESS;
}

void nand_device_unregister(nand_device_t *_nand)
{
	device_unregister(&_nand->device);
}

error_t nand_device_read_single_page(nand_device_t *_dev, uint32_t _chip, uint32_t _block,
		uint32_t _page, uint8_t *_buffer, uint8_t *_spareBuffer, uint32_t _disable_aes)
{
	if(!_dev->read_single_page)
		return ENOENT;

	return _dev->read_single_page(_dev, _chip, _block, _page, _buffer, _spareBuffer, _disable_aes);
}

error_t nand_device_write_single_page(nand_device_t *_dev, uint32_t _chip, uint32_t _block,
		uint32_t _page, uint8_t *_buffer, uint8_t *_spareBuffer)
{
	if(!_dev->write_single_page)
		return ENOENT;

	return _dev->write_single_page(_dev, _chip, _block, _page, _buffer, _spareBuffer);
}

error_t nand_device_erase_single_block(nand_device_t *_dev, uint32_t _chip, uint32_t _block)
{
	if(!_dev->erase_single_block)
		return ENOENT;

	return _dev->erase_single_block(_dev, _chip, _block);
}

error_t nand_device_read_special_page(nand_device_t *_dev, uint32_t _ce,
		const char _page[NAND_SPECIAL_PAGE_SIGNATURE_SIZE], uint8_t *_buffer, size_t _amt)
{
	enum { lengthOffset = 0x34, payloadOffset = 0x38 };
	uint16_t bankAddressSpace, numCE;
	uint32_t bytesPerPage, blocksPerCE, pagesPerBlock, blocksPerBank;

	if(!_dev || !_page)
		return EINVAL;
	if(FAILED(nand_device_get_info(_dev, diBytesPerPage, &bytesPerPage, sizeof(bytesPerPage))) ||
			FAILED(nand_device_get_info(_dev, diBlocksPerCE, &blocksPerCE, sizeof(blocksPerCE))) ||
			FAILED(nand_device_get_info(_dev, diPagesPerBlock, &pagesPerBlock, sizeof(pagesPerBlock))) ||
			FAILED(nand_device_get_info(_dev, diBlocksPerBank_dw, &blocksPerBank, sizeof(blocksPerBank))) ||
			FAILED(nand_device_get_info(_dev, diBankAddressSpace, &bankAddressSpace, sizeof(bankAddressSpace))) ||
			FAILED(nand_device_get_info(_dev, diNumCE, &numCE, sizeof(numCE))))
		return EINVAL;
	if(_ce >= numCE || bytesPerPage < payloadOffset || !blocksPerCE || !pagesPerBlock ||
			!blocksPerBank || bankAddressSpace < blocksPerBank)
		return EINVAL;

	uint32_t lastBlock = blocksPerCE - 1;
	if((uint64_t)(lastBlock / blocksPerBank) * bankAddressSpace + lastBlock % blocksPerBank > 0xffffffffU)
		return EINVAL;

	uint8_t *buffer = memalign(DMA_ALIGN, bytesPerPage);
	if(!buffer)
		return ENOMEM;

	error_t result = ENOENT;
	uint32_t lowestBlock = blocksPerCE - blocksPerCE / 10;
	for(uint32_t nextBlock = blocksPerCE; nextBlock > lowestBlock;)
	{
		uint32_t block = --nextBlock;
		uint32_t physicalBlock = (block / blocksPerBank) * bankAddressSpace + block % blocksPerBank;
		int badBlockCount = 0;
		for(uint32_t page = 0; page < pagesPerBlock && badBlockCount <= 2; page++)
		{
			error_t ret = nand_device_read_single_page(_dev, _ce, physicalBlock, page, buffer, NULL, 0);
			if(ret != SUCCESS) {
				if(ret == 1)
					badBlockCount++;
				continue;
			}
			if(memcmp(buffer, _page, NAND_SPECIAL_PAGE_SIGNATURE_SIZE) != 0)
				continue;

			uint32_t amt = (uint32_t)buffer[lengthOffset] |
				((uint32_t)buffer[lengthOffset + 1] << 8) |
				((uint32_t)buffer[lengthOffset + 2] << 16) |
				((uint32_t)buffer[lengthOffset + 3] << 24);
			if(amt > bytesPerPage - payloadOffset) {
				result = EIO;
				continue;
			}
			if(_buffer)
				memcpy(_buffer, buffer + payloadOffset, MIN(amt, _amt));
			free(buffer);
			return SUCCESS;
		}
	}

	free(buffer);
	return result;
}

error_t nand_device_enable_encryption(nand_device_t *_dev, int _enabled)
{
	if(_dev->enable_encryption)
		return _dev->enable_encryption(_dev, _enabled);

	return ENOENT;
}

error_t nand_device_enable_data_whitening(nand_device_t *_dev, int _enabled)
{
	if(_dev->enable_data_whitening)
		return _dev->enable_data_whitening(_dev, _enabled);

	return ENOENT;
}

error_t nand_device_set_ftl_region(nand_device_t *_dev, uint32_t _lpn, uint32_t _a2, uint32_t _count, void *_buf)
{
	if(_dev->set_ftl_region)
	{
		_dev->set_ftl_region(_lpn, _a2, _count, _buf);
		return SUCCESS;
	}

	return ENOENT;
}
