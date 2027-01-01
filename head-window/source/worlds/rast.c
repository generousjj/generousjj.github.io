// Fills a position map for an atlas page: for each texel, the 3D point it covers. Triangles are grown by `grow` texels.
#include <math.h>
#include <stdlib.h>
void rast(int n,const float*uv,const float*p,int W,float grow,float*out,float*best){
 for(int t=0;t<n;t++){const float*u=uv+6*t,*q=p+9*t;
  double ax=u[0],ay=u[1],bx=u[2],by=u[3],cx=u[4],cy=u[5];
  double A=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax); if(fabs(A)<1e-9)continue;
  double la=hypot(cx-bx,cy-by),lb=hypot(ax-cx,ay-cy),lc=hypot(bx-ax,by-ay),F=fabs(A);
  int x0=floor(fmin(ax,fmin(bx,cx))-grow),x1=ceil(fmax(ax,fmax(bx,cx))+grow),y0=floor(fmin(ay,fmin(by,cy))-grow),y1=ceil(fmax(ay,fmax(by,cy))+grow);
  if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=W)x1=W-1;if(y1>=W)y1=W-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){double X=x+.5,Y=y+.5;
   double a=((bx-X)*(cy-Y)-(by-Y)*(cx-X))/A,b=((cx-X)*(ay-Y)-(cy-Y)*(ax-X))/A,c=1-a-b;
   double d=fmax(-a*F/la,fmax(-b*F/lb,-c*F/lc)); // distance outside, texels
   if(d>grow)continue; if(d<0)d=0; int k=y*W+x; if(d>=best[k])continue; best[k]=d;
   if(d>0){ // clamp to the triangle, then keep a little of the extrapolation
    double s=fmax(a,0)+fmax(b,0)+fmax(c,0),ca=fmax(a,0)/s,cb=fmax(b,0)/s,cc=fmax(c,0)/s;a=.98*ca+.0066667;b=.98*cb+.0066667;c=.98*cc+.0066667;}
   for(int j=0;j<3;j++)out[3*k+j]=a*q[j]+b*q[3+j]+c*q[6+j];}}}
