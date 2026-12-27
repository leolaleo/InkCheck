// Single-crop CRNN inference. Layout is HWC, with PyTorch's i,f,g,o LSTM gate order.
#define N 128
#define W 4128
#define WIDTH (W/4)
typedef unsigned char byte;
#define EXPORT(x) __attribute__((export_name(#x)))
extern double exp(double);
extern double tanh(double);
static float model[3400000], a[48*W*32], b[24*(W/2)*64];
static float features[3][WIDTH*2*N], gates[4*N], logits[256];
static byte gray[48*W];
static float result[WIDTH*2];
EXPORT(weights) float *weights(void){ return model; }
EXPORT(input) byte *input(void){ return gray; }
static inline void add(float *restrict out, const float *restrict w, float x, int n){
    for(int i=0;i<n;i++) out[i]+=w[i]*x;
}
static inline void affine(float *out, const float *weights, const float *in, int count, int n){
    for(int i=0;i<count;i++,weights+=n) add(out,weights,in[i],n);
}
static float *conv(float *in,float *out,int h,int w,int ni,int no,float *p,int last){
    int kw=last?1:3, oh=last?1:h;
    float *bias=p+3*kw*ni*no;
    for(int y=0;y<oh;y++) for(int x=0;x<w;x++) {
        float *v=out+(y*w+x)*no;
        for(int o=0;o<no;o++) v[o]=bias[o];
        for(int dy=0;dy<3;dy++){
            int iy=y+dy-(last?0:1);
            if(iy<0||iy>=h)continue;
            for(int dx=0;dx<kw;dx++){
                int ix=x+dx-kw/2;
                if(ix<0||ix>=w)continue;
                const float *s=in+(iy*w+ix)*ni;
                affine(v,p+(dy*kw+dx)*ni*no,s,ni,no);
            }
        }
        for(int o=0;o<no;o++) v[o]=v[o]>0?v[o]:0;
    }
    return bias+no;
}
static inline float max2(float x,float y){return x>y?x:y;}
static void pool(float *p,int h,int w,int c,int sw){
    for(int y=0;y<h/2;y++) for(int x=0;x<w/sw;x++) {
        float *q=p+(y*2*w+x*sw)*c, *to=p+(y*(w/sw)+x)*c;
        for(int i=0;i<c;i++){
            float v=max2(q[i],q[i+w*c]);
            if(sw==2) v=max2(v,max2(q[i+c],q[i+w*c+c]));
            to[i]=v;
        }
    }
}
static inline float sigmoid(float x){return 1.f/(1.f+(float)exp(-x));}
static float *lstm(float *x,float *dest,int t,int ni,float *p){
    for(int d=0;d<2;d++){
        float cell[N]={0}, state[N]={0};
        float *hi=p+ni*4*N,*bias=hi+N*4*N;
        for(int step=0;step<t;step++){
            int k=d?t-1-step:step;
            for(int i=0;i<4*N;i++) gates[i]=bias[i];
            affine(gates,p,x+k*ni,ni,4*N);
            affine(gates,hi,state,N,4*N);
            for(int i=0;i<N;i++){
                cell[i]=sigmoid(gates[i+N])*cell[i]+sigmoid(gates[i])*(float)tanh(gates[i+2*N]);
                dest[(2*k+d)*N+i]=state[i]=sigmoid(gates[i+3*N])*(float)tanh(cell[i]);
            }
        }
        p=bias+4*N;
    }
    return p;
}
EXPORT(encode) void encode(int offset,int net,int width){
    if(width<4||width>4096||net<0||net>2||offset<0||offset>2400000)return;
    int w=width+32;
    for(int y=0;y<48;y++)for(int x=0;x<w;x++)
        b[y*w+x]=x<width?1.f-gray[y*width+x]/255.f:0.f;
    float *p=conv(b,a,48,w,1,32,model+offset,0);pool(a,48,w,32,2);w/=2;
    p=conv(a,b,24,w,32,64,p,0);pool(b,24,w,64,2);w/=2;
    p=conv(b,a,12,w,64,96,p,0);
    p=conv(a,b,12,w,96,96,p,0);pool(b,12,w,96,1);
    p=conv(b,a,6,w,96,128,p,0);pool(a,6,w,128,1);
    p=conv(a,b,3,w,128,128,p,1);
    p=lstm(b,a,width/4,128,p);
    lstm(a,features[net],width/4,256,p);
}
EXPORT(readout) float *readout(int offset,int net,int t,int classes){
    if(t<1||t>WIDTH||classes>256||classes<2||net<0||net>2||offset<0||offset+classes*257>3400000)return 0;
    float *w=model+offset, *bias=w+256*classes;
    for(int j=0;j<t;j++){
        for(int i=0;i<classes;i++) logits[i]=bias[i];
        affine(logits,w,features[net]+256*j,256,classes);
        int best=0;
        for(int i=1;i<classes;i++) if(logits[i]>logits[best]) best=i;
        double den=0;
        for(int i=0;i<classes;i++) den+=exp(logits[i]-logits[best]);
        result[2*j]=best;
        result[2*j+1]=1.0/den;
    }
    return result;
}
