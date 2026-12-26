// SPDX-License-Identifier: Apache-2.0
/* macOS sometimes keeps a dead entry for the tablet after it restarted, and
 * then adb never finds it again. This makes the Mac look at the port anew.
 * rom/inputs/prepare.sh compiles it to local/usbreset. */
#include <CoreFoundation/CoreFoundation.h>
#include <IOKit/IOCFPlugIn.h>
#include <IOKit/IOKitLib.h>
#include <IOKit/usb/IOUSBLib.h>
#include <stdio.h>

static int reset(io_service_t service)
{
	IOCFPlugInInterface **plugin;
	IOUSBDeviceInterface187 **device;
	SInt32 score;
	int result;

	if (IOCreatePlugInInterfaceForService(service, kIOUSBDeviceUserClientTypeID,
					      kIOCFPlugInInterfaceID, &plugin, &score))
		return 1;
	result = (*plugin)->QueryInterface(plugin, CFUUIDGetUUIDBytes(kIOUSBDeviceInterfaceID187),
					   (void **)&device);
	IODestroyPlugInInterface(plugin);
	if (result)
		return 1;
	(*device)->USBDeviceOpenSeize(device);
	(*device)->ResetDevice(device);
	result = (*device)->USBDeviceReEnumerate(device, 0);
	(*device)->USBDeviceClose(device);
	(*device)->Release(device);
	return result != 0;
}

static int vendor(io_service_t service)
{
	int id = 0;
	CFNumberRef number = IORegistryEntryCreateCFProperty(service, CFSTR("idVendor"), NULL, 0);

	if (number) {
		CFNumberGetValue(number, kCFNumberIntType, &id);
		CFRelease(number);
	}
	return id;
}

int main(void)
{
	io_iterator_t list;
	io_service_t service;
	int found = 0, id;

	/* Walk the USB tree: a search by class leaves out entries that never got registered. */
	if (IORegistryCreateIterator(kIOMainPortDefault, "IOUSB", kIORegistryIterateRecursively, &list))
		return 1;
	while ((service = IOIteratorNext(list))) {
		id = vendor(service);
		if (id == 0x18d1 || id == 0x0bb4)  /* Android, HTC as used by MediaTek */
			found += !reset(service);
		IOObjectRelease(service);
	}
	IOObjectRelease(list);
	printf("%d reset\n", found);
	return !found;
}
