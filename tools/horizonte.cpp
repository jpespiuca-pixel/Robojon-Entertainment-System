// Horizonte: emissividade artística sobre trajetórias de luz de Schwarzschild.
// A saída RGB24 é convertida em JPEG por tools/horizonte.sh, fora da sessão live.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
using namespace std;

constexpr int W=1440, H=810, N=W*H, period=120;
constexpr float pi=M_PI, critical=5.1961524f;
struct Color {
    float r=0, g=0, b=0;
    Color operator+(Color c)const{return {r+c.r,g+c.g,b+c.b};}
    Color operator-(Color c)const{return {r-c.r,g-c.g,b-c.b};}
    Color operator*(float s)const{return {s*r,s*g,s*b};}
};
float sq(float a){return a*a;}
float sat(float a){return clamp(a,0.f,1.f);}
float smooth(float a){a=sat(a);return a*a*(3-2*a);}
float mix(float a,float b,float t){return a+(b-a)*t;}
float randomAt(int x,int y){
    unsigned n=unsigned(x)*0x9e3779b9u+unsigned(y)*0x85ebca77u;
    n=(n^(n>>16))*0x7feb352du;
    n=(n^(n>>15))*0x846ca68bu;
    return (n^(n>>16))*(1.f/4294967296.f);
}
float noise(float x,float y,int repeat=65536){
    int i=floor(x), j=floor(y);
    float a=smooth(x-i),b=smooth(y-j);
    int u=i&(repeat-1),v=(i+1)&(repeat-1);
    return mix(mix(randomAt(u,j),randomAt(v,j),a),mix(randomAt(u,j+1),randomAt(v,j+1),a),b);
}
// u=M/r. Uma trajetória completa é reutilizada para raios do mesmo impacto.
constexpr int rays=12288, steps=1024;
constexpr double dphi=3*M_PI/steps;
static float path[rays][steps];
void geodesics(){
    for(int i=0;i<rays;++i){
        double u=0, v=1./((i+.5)*32/rays);
        for(int j=0;j<steps;++j){
            path[i][j]=u;
            v+=.5*dphi*(3*u*u-u);
            u+=dphi*v;
            if(u<0 || u>.5) break;
            v+=.5*dphi*(3*u*u-u);
        }
    }
}
struct Ray {
    float u=0, phase=0, rate=0;
    Color glow;
};
struct Pixel {
    Color sky;
    Ray disk[2];
};
static Pixel geom[N];
static float texture[2048][1024];

void plasma(){
    for(int j=0;j<2048;j++)for(int i=0;i<1024;i++){
        float u=i/1024.f, v=j/2048.f;
        float warp=(noise(8*u,19*v,8)-.5f)*.016f+
                   (noise(32*u,90*v,32)-.5f)*.004f;
        float t=v+warp;
        float f=.56f*noise(4*u,43*t,4)+.31f*noise(8*u,112*t,8)
               +.28f*noise(16*u,255*t,16)+.21f*noise(32*u,630*t,32)
               +.14f*noise(64*u,1010*t,64)+.10f*noise(256*u,2000*t,256);
        texture[j][i]=.095f+powf(f,4)*1.85f;
    }
}
Color cosmos(float x,float y,float impact){
    if(impact<critical) return {.0004f,.0006f,.0028f};
    float k=.7f+smooth((impact-critical)*.7f)*.3f;
    float a=x*.004f, b=y*.005f;
    float t=b-.6f*a+1.8f*noise(a,b);
    float f=0,amp=.48f;
    for(int i=0;i<7;++i){
        f+=amp*noise(a,t);amp*=.62f;
        a=a*2.1f+5; t=t*2.05f+3;
    }
    f=powf(f,3.7f);
    float purple=noise(.003f*x,.004f*y+22);
    return (Color{.006f,.012f,.045f}+Color{.19f*purple,.088f,.34f}*f)*k;
}
void setup(){
    geodesics();
    plasma();
    const float tilt=.178f, inc=.165f;
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){
        Pixel &px=geom[y*W+x];
        float dx=x-W*.54f, dy=H*.477f-y;
        float r=hypotf(dx,dy)+1e-5f, b=r/34.f;
        float qx=(dx*cosf(tilt)+dy*sinf(tilt))/r;
        float qy=(dy*cosf(tilt)-dx*sinf(tilt))/r;
        px.sky=cosmos(dx,dy,b);
        float ring=abs(b-critical);
        float power=.93f*expf(-110*ring)+.11f*expf(-7*ring)+.09f*expf(-1.35f*ring);
        px.sky=px.sky+Color{.42f,.81f,1.25f}*(power*(1-.49f*qx));
        if(b>31.9f) continue;
        int idx=int(b*rays/32);
        float angle=atan2f(sinf(inc),-qy*cosf(inc));
        for(int k=0;k<2;k++,angle+=pi){
            float index=angle/dphi;
            int j=int(index);
            float u=mix(path[idx][j],path[idx][j+1],index-j);
            if(u<=0) continue;
            float rad=1/u;
            if(rad<=4.6f||rad>=37.f)continue;
            float az=atan2f(-cosf(inc)*cosf(angle)+qy*sinf(inc)*sinf(angle),qx*sinf(angle));
            float logR=logf(rad/4.6f);
            float brightness=smooth(logR/.17f)*expf(-2.4f*logR)*smooth((37-rad)/19);
            float velocity=1.f/sqrtf(rad-2);
            float doppler=1/(1+velocity*qx*.77f);
            float lum=brightness*doppler*doppler*doppler*(k?.75f:1.58f);
            lum*=.87f+.20f*cosf(85*logR)+.08f*sinf(242*logR);
            float warm=smooth((qx+.32f)*.88f + .32f*logR);
            Color color=Color{.22f,.75f,1.42f}*(1-warm)+Color{1.42f,.33f,.21f}*warm;
            color=color+Color{.46f,.14f,.55f}*expf(-sq((logR-.69f)*2.5f));
            px.disk[k]={logR*.47f,az/(2*pi)+logR*.79f,
                        clamp(2.7f*expf(-1.5f*logR),.12f,2.95f),color*lum};
            if(!k)px.sky=px.sky*(1-.9f*smooth(brightness*13));
        }
    }
    // Estrelas pontuais com picos de difração nas mais brilhantes.
    mt19937 rng(27);
    for(int i=0;i<7300;i++){
        int x=10+rng()%(W-20),y=10+rng()%(H-20);
        if(hypotf(x-W*.54f,y-H*.477f)<critical*34+5)continue;
        float z=powf(randomAt(x,y),12),h=randomAt(y,x);
        float size=.22f+z*.5f;
        Color light=(Color{.51f,.73f,1.1f}*(1-h)+Color{1,.75f,.66f}*h)*(.035f+z*.73f);
        for(int j=-8;j<=8;j++)for(int k=-8;k<=8;k++){
            float d=k*k+j*j;
            float shine=expf(-d/(size*size))+.056f*z*expf(-d/8);
            if(z>.94f&&(k==0||j==0))shine+=.19f*expf(-d/17);
            geom[(y+j)*W+x+k].sky=geom[(y+j)*W+x+k].sky+light*shine;
        }
    }
}
float turbulent(const Ray& d,float t){
    float x=1024*d.phase;
    const float *row=texture[int(d.u*2047)];
    auto sample=[&](int rate){
        float f=x-(rate*1024)*t;
        int i=floorf(f);
        return mix(row[i&1023],row[(i+1)&1023],f-i);
    };
    int k=int(d.rate);
    return mix(sample(k),sample(k+1),smooth(d.rate-k));
}
static Color frame[N], light[N], scratch[N];
void blur(int radius){
    for(int y=0;y<H;y++){
        Color sum;
        Color *line=light+W*y;
        for(int x=-radius;x<=radius;x++)sum=sum+line[max(0,x)];
        for(int x=0;x<W;x++){
            scratch[y*W+x]=sum*(1.f/(2*radius+1));
            sum=sum+line[min(W-1,x+radius+1)]-line[max(0,x-radius)];
        }
    }
    for(int x=0;x<W;x++){
        Color sum;
        for(int y=-radius;y<=radius;y++)sum=sum+scratch[max(0,y)*W+x];
        for(int y=0;y<H;y++){
            light[y*W+x]=sum*(1.f/(2*radius+1));
            sum=sum+scratch[min(H-1,y+radius+1)*W+x]-scratch[max(0,y-radius)*W+x];
        }
    }
}
unsigned char tone(float v){
    return (unsigned char)(255*sat(1.f-expf(-max(0.f,v)*1.48f)));
}
void render(float t){
    for(int i=0;i<N;i++){
        const Pixel &p=geom[i];
        Color c=p.sky;
        for(const Ray &d:p.disk)if(d.u>0)c=c+d.glow*turbulent(d,t);
        frame[i]=c;
        light[i]=c*sat((max({c.r,c.g,c.b})-.12f)*3);
    }
    for(auto [radius,gain]:{pair{4,.43f},pair{18,.33f},pair{62,.29f}}){
        blur(radius);
        for(int i=0;i<N;i++)frame[i]=frame[i]+light[i]*gain;
    }
    static unsigned char pixels[N*3];
    for(int i=0;i<N;i++){
        Color c=frame[i];
        pixels[3*i]=tone(c.r);pixels[3*i+1]=tone(c.g);pixels[3*i+2]=tone(c.b);
    }
    fwrite(pixels,1,sizeof pixels,stdout);
}
int main(int argc,char**argv){
    setup();
    int frames=argc>1?atoi(argv[1]):period;
    for(int f=0;f<frames;f++)render(float(f)/period);
}
