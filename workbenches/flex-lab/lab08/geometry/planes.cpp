#include <vector>
#include <algorithm>
#include <cmath>
#include <map>
#include <cstdint>
#include <cstdio>
struct P{double x,y;};
struct Tri{int i;double lo,hi,bottom,top,height;P p[3];bool up;};
double cross(P a,P b,P c){return (b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x);}
double overlap(const Tri&a,const Tri&b){
 P p[12],q[12];int n=3;for(int k=0;k<3;k++)p[k]=a.p[k];
 const double sign=cross(b.p[0],b.p[1],b.p[2])>0?1:-1;
 for(int e=0;e<3&&n;e++){
  P u=b.p[e],v=b.p[(e+1)%3];int m=0;
  for(int k=0;k<n;k++){
   P prev=p[(k+n-1)%n],cur=p[k];double dp=cross(u,v,prev)*sign,dc=cross(u,v,cur)*sign;
   if((dp>0)!=(dc>0)){double t=dp/(dp-dc);q[m++]={prev.x+t*(cur.x-prev.x),prev.y+t*(cur.y-prev.y)};}
   if(dc>0)q[m++]=cur;
  }n=m;for(int k=0;k<m;k++)p[k]=q[k];
 }
 if(n<3)return 0;
 double ar=0;for(int i=1;i<n-1;i++)ar+=cross(p[0],p[i],p[i+1]);return fabs(ar)*.5;
}
extern "C" int scan_planes(const double* xyz,int nt,double range,double min_area,int maxout,int32_t *a,int32_t *b,double *area,double *delta,int32_t *same){
 std::map<int,std::vector<Tri>> groups;
 for(int i=0;i<nt;i++){
  const double*p=xyz+i*9;double yl=std::min({p[1],p[4],p[7]}),yh=std::max({p[1],p[4],p[7]});
  if(yh-yl>0.00025)continue;
  double h=(p[1]+p[4]+p[7])/3;
  Tri t={i,std::min({p[0],p[3],p[6]}),std::max({p[0],p[3],p[6]}),std::min({p[2],p[5],p[8]}),std::max({p[2],p[5],p[8]}),h,{{p[0],p[2]},{p[3],p[5]},{p[6],p[8]}},false};
  double ar=cross(t.p[0],t.p[1],t.p[2]);if(std::abs(ar)<2*min_area)continue;t.up=ar<0;
  groups[(int)floor(h/range)].push_back(t);
 }
 for(auto& kv:groups)std::sort(kv.second.begin(),kv.second.end(),[](auto&a,auto&b){return a.lo<b.lo;});
 int u=0;
 for(auto& kv:groups){
  const auto &g=kv.second;
  for(int step=0;step<=1;step++){
   auto it=groups.find(kv.first+step);if(it==groups.end())continue;const auto& h=it->second;
   for(int ia=0;ia<(int)g.size();ia++){
    const auto& ta=g[ia];auto start=step?h.begin():h.begin()+ia+1;
    for(auto jt=start;jt!=h.end()&&jt->lo<ta.hi;jt++){
     const auto&tb=*jt;if(tb.hi<=ta.lo||ta.bottom>=tb.top||tb.bottom>=ta.top||fabs(ta.height-tb.height)>range||(!ta.up&&!tb.up))continue;
     double ar=overlap(ta,tb);if(ar<min_area)continue;
     if(u==maxout)return -1;
     a[u]=ta.i;b[u]=tb.i;area[u]=ar;delta[u]=fabs(ta.height-tb.height);same[u]=ta.up==tb.up;u++;
    }
   }
  }
 }
 return u;
}
