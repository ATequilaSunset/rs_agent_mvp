#include<stdio.h>
extern void *rsvg_handle_new_from_file(char*, void*);
extern void *cairo_image_surface_create(int,int,int);
extern void *cairo_create(void*);
extern int rsvg_handle_render_cairo(void*,void*);
extern int cairo_surface_write_to_png(void*,char*);
extern void cairo_scale(void*,double,double);
int main(int argc,char**argv){
void *handle=rsvg_handle_new_from_file(argv[1],NULL);
if(!handle)return 2;
void *s=cairo_image_surface_create(0,1400,1498), *c=cairo_create(s);
cairo_scale(c,1.75,1.75);if(!rsvg_handle_render_cairo(handle,c))return 3;
return cairo_surface_write_to_png(s,argv[2]);}
