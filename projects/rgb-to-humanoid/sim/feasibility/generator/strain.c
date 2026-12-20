// Per-tetrahedron strain hardening. Only the elastic tensor is written.
// D = deformed edges * inverse(rest edges), E = (D^T D - I)/2.
// At nu=.30, StVK energy / shear modulus = E:E + .75 tr(E)^2.
#include <math.h>
double update(int n,const int *elem,const double *rest,const double *q,
              const double *inv,const double *base,double *K,double scale){
 double low=1e99;
 for(int t=0;t<n;t++,elem+=4,inv+=9,K+=24,base+=24){
  double D[9];
  for(int i=0;i<3;i++){
   int a=3*elem[0]+i;
   double u[3];
   for(int j=0;j<3;j++){
    int b=3*elem[j+1]+i;
    u[j]=(rest[b]+q[b])-(rest[a]+q[a]);
   }
   for(int j=0;j<3;j++)D[3*i+j]=u[0]*inv[j]+u[1]*inv[3+j]+u[2]*inv[6+j];
  }
  double J=D[0]*(D[4]*D[8]-D[5]*D[7])-D[1]*(D[3]*D[8]-D[5]*D[6])+D[2]*(D[3]*D[7]-D[4]*D[6]);
  if(!isfinite(J))return -1e99;
  if(J<low)low=J;
  double e=0,tr=0;
  for(int i=0;i<3;i++)for(int j=i;j<3;j++){
   double a=.5*(D[i]*D[j]+D[3+i]*D[3+j]+D[6+i]*D[6+j]-(i==j));
   if(i==j)tr+=a;
   e+=(i==j?1:2)*a*a;
  }
  double r=(e+.75*tr*tr)/scale;
  double factor=1+fmin(200,r*r);
  for(int j=0;j<24;j++)K[j]=base[j]*factor;
 }
 return low;
}
