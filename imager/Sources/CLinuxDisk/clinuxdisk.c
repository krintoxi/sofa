#ifdef __linux__
#define _GNU_SOURCE
#include "clinuxdisk.h"
#include <errno.h>
#include <fcntl.h>
#include <linux/cdrom.h>
#include <linux/fs.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

#ifndef BLKGETDISKSEQ
#define BLKGETDISKSEQ _IOR(0x12, 128, __u64)
#endif

int clinuxdisk_open(const char *path, int *fd) {
    int f = open(path, O_RDWR | O_EXCL | O_DIRECT | O_CLOEXEC | O_NOFOLLOW);
    if (f < 0) return errno;
    struct stat st;
    if (fstat(f, &st) != 0) { int e = errno; close(f); return e; }
    if (!S_ISBLK(st.st_mode)) { close(f); return ENOTBLK; }
    *fd = f;
    return 0;
}

int clinuxdisk_facts(int fd, uint64_t *bytes, uint32_t *sector, uint32_t *major_, uint32_t *minor_, uint64_t *sequence) {
    struct stat st;
    int s = 0;
    __u64 b = 0, q = 0;
    if (fstat(fd, &st) != 0) return errno;
    if (ioctl(fd, BLKGETSIZE64, &b) != 0) return errno;
    if (ioctl(fd, BLKSSZGET, &s) != 0) return errno;
    if (ioctl(fd, BLKGETDISKSEQ, &q) != 0) q = 0;
    *bytes = b;
    *sector = (uint32_t)s;
    *major_ = major(st.st_rdev);
    *minor_ = minor(st.st_rdev);
    *sequence = q;
    return 0;
}

int clinuxdisk_unmount(const char *at) {
    return umount2(at, UMOUNT_NOFOLLOW) == 0 ? 0 : errno;
}

int clinuxdisk_eject(int fd) {
    return ioctl(fd, CDROMEJECT, 0) == 0 ? 0 : errno;
}
#endif
