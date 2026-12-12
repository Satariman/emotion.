#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
static void block_if_armed(const char *dest) {
 if (dest && strstr(dest,"/data/store.json") && access("/data/probe-arm",F_OK)==0) {
  int fd=open("/data/probe-reached",O_WRONLY|O_CREAT|O_TRUNC,0666); if(fd>=0){write(fd,"before rename\n",14);close(fd);} for(;;) pause();
 }
}
int rename(const char *a,const char *b){block_if_armed(b);int (*f)(const char*,const char*)=dlsym(RTLD_NEXT,"rename");return f(a,b);}
int renameat(int x,const char *a,int y,const char *b){block_if_armed(b);int (*f)(int,const char*,int,const char*)=dlsym(RTLD_NEXT,"renameat");return f(x,a,y,b);}
