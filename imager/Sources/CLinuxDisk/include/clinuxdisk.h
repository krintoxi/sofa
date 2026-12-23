// The Linux calls a write needs that Swift doesn't see (ioctls made of macros). Each returns 0, or an errno value.
#ifndef CLINUXDISK_H
#define CLINUXDISK_H
#include <stdint.h>

/// Opens a whole disk to read and write, alone (O_EXCL: EBUSY while any part of it is mounted or otherwise held, and no
/// part can be mounted until it's closed) and past the system's cache (O_DIRECT: what's read back comes from the disk).
int clinuxdisk_open(const char *path, int *fd);

/// What the open disk says about itself. `sequence` is 0 when the kernel doesn't count disks (before 5.15).
int clinuxdisk_facts(int fd, uint64_t *bytes, uint32_t *sector, uint32_t *major, uint32_t *minor, uint64_t *sequence);

/// Unmounts what's mounted at `at`, never by force.
int clinuxdisk_unmount(const char *at);

/// Ejects the medium, as eject(1) does for a stick.
int clinuxdisk_eject(int fd);
#endif
