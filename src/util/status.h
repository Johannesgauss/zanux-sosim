#ifndef UTIL_STATUS_H
#define UTIL_STATUS_H
typedef enum {
    STATUS_OK = 0,
    STATUS_ERR_IO,
    STATUS_ERR_NOT_FOUND,
    STATUS_ERR_NO_MEM,   
    STATUS_ERR_INVALID,
    STATUS_ERR_NO_SPACE,
} status_t;
#endif // UTIL_STATUS_H
