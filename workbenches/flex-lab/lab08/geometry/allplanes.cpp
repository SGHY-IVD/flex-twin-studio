// General orientation, same-facing coplanar candidate test for exposed panel review.
#include "planes.cpp"
#include <array>
using V=std::array<double,3>;
V sub(V a,V b){return {a[0]-b[0],a[1]-b[1],a[2]-b[2]};}
V cross3(V a,V b){return {a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]};}
double dot(V a,V b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
struct T3{V min,max,v[3],norm,mean;int index;};
struct BV{V lo,hi;int start,end,left,right;};
struct Tester {
std::vector<T3> ts;std::vector<BV> tree;int cap,count=0;int32_t*aa,*bb;double*ar,*dy;
int build(int begin,int end) {
 BV node={{1e20,1e20,1e20},{-1e20,-1e20,-1e20},begin,end,-1,-1};
 for(int i=begin;i<end;i++)for(int k=0;k<3;k++){node.lo[k]=std::min(node.lo[k],ts[i].min[k]);node.hi[k]=std::max(node.hi[k],ts[i].max[k]);}
 int id=tree.size();tree.push_back(node);if(end-begin<=12)return id;
 V ext=sub(node.hi,node.lo);int ax=std::max_element(ext.begin(),ext.end())-ext.begin();int mid=(end+begin)/2;
 std::nth_element(ts.begin()+begin,ts.begin()+mid,ts.begin()+end,[ax](auto&a,auto&b){return a.mean[ax]<b.mean[ax];});
 int l=build(begin,mid),r=build(mid,end);tree[id].left=l;tree[id].right=r;return id;
}
void scan(int ind,int id) {
 auto &a=ts[ind];auto &n=tree[id];
 if(n.end<=ind+1)return;
 for(int k=0;k<3;k++)if(a.max[k]<n.lo[k]-.025||a.min[k]>n.hi[k]+.025)return;
 if(n.left>=0){scan(ind,n.left);scan(ind,n.right);return;}
 for(int i=std::max(ind+1,n.start);i<n.end;i++){
   auto &b=ts[i];
   if(dot(a.norm,b.norm)<0.99999962)continue;
   double dist=0;for(int j=0;j<3;j++)dist=std::max(dist,std::max(fabs(dot(a.norm,sub(b.v[j],a.v[0]))),fabs(dot(b.norm,sub(a.v[j],b.v[0])))));
   if(dist>.025)continue;
   int k=0;for(int j=1;j<3;j++)if(fabs(a.norm[j])>fabs(a.norm[k]))k=j;
   int u=(k+1)%3,v=(k+2)%3;Tri ta{},tb{};
   for(int j=0;j<3;j++){ta.p[j]={a.v[j][u],a.v[j][v]};tb.p[j]={b.v[j][u],b.v[j][v]};}
   double area=overlap(ta,tb)/fabs(a.norm[k]);if(area<.006)continue;
   if(count<cap){aa[count]=a.index;bb[count]=b.index;ar[count]=area;dy[count]=dist;}count++;
 }
}
};
extern "C" int oriented(const double* xyz,int nt,int cap,int32_t*aa,int32_t*bb,double*ar,double*dy){
 Tester t;t.cap=cap;t.aa=aa;t.bb=bb;t.ar=ar;t.dy=dy;
 for(int i=0;i<nt;i++){
  T3 a{};a.index=i;
  for(int j=0;j<3;j++){for(int k=0;k<3;k++)a.v[j][k]=xyz[9*i+3*j+k];}
  a.norm=cross3(sub(a.v[1],a.v[0]),sub(a.v[2],a.v[0]));
  double len=sqrt(dot(a.norm,a.norm));if(len<.012)continue;
  for(int k=0;k<3;k++){a.norm[k]/=len;a.min[k]=std::min({a.v[0][k],a.v[1][k],a.v[2][k]});a.max[k]=std::max({a.v[0][k],a.v[1][k],a.v[2][k]});a.mean[k]=(a.min[k]+a.max[k])*.5;}
  if(a.norm[1]>.9999999)continue; // upward horizontal already covered by catalogue pass
  t.ts.push_back(a);
 }
 if(t.ts.size()){t.build(0,t.ts.size());for(int i=0;i<(int)t.ts.size();i++)t.scan(i,0);}
 return t.count;
}
