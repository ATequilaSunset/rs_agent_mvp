// Rasterize a local SVG chart through librsvg and cairo (both available at runtime).
#include <stdio.h>
#include <stdlib.h>
extern void *rsvg_handle_new_from_file(const char*,void*);
extern int rsvg_handle_render_cairo(void*,void*);
extern void *cairo_image_surface_create(int,int,int);
extern void *cairo_create(void*);
extern int cairo_surface_write_to_png(void*,const char*);
int main(int argc,char **argv){
  if(argc!=5) return 1;
  void *svg=rsvg_handle_new_from_file(argv[4],NULL);
  if(!svg) return 4;
  void *surface=cairo_image_surface_create(0,atoi(argv[1]),atoi(argv[2]));
  if(!rsvg_handle_render_cairo(svg,cairo_create(surface))) return 5;
  return cairo_surface_write_to_png(surface,argv[3]);
}
