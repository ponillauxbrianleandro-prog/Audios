ROOT := $(abspath ..)
LM := $(ROOT)/third_party/local
all: $(ROOT)/third_party/local/lib/libmypaint_shim.so
$(ROOT)/third_party/local/lib/libmypaint_shim.so: mypaint_shim.c
	gcc -O2 -fPIC -shared -I$(LM)/include/libmypaint-2.0 $< -o $@ -L$(LM)/lib -lmypaint-2.0 -lm -Wl,-rpath,$(LM)/lib
