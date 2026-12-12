/* E5 four 3-D receptive fields and one voxelwise head on Apple Accelerate.
 * NCDHW, CPU float, flattened x-fast. Each invocation owns all work memory.
 * Inputs are passed by the Python boundary after shape, finiteness and digest checks. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <arm_neon.h>
#if defined(E5_SLEEF)
#include <sleef.h>
#endif

extern void sgemm_(const char *, const char *, const int *, const int *, const int *,
                   const float *, const float *, const int *, const float *, const int *,
                   const float *, float *, const int *);

static int supported(int64_t x, int64_t y, int64_t z) {
    return (x == 12 && y == 6 && z == 3) || (x == 24 && y == 12 && z == 6);
}

static void patches(float *out, const float *image, int x, int y, int z,
                    int channels, int dy, int dx) {
    const int n = x * y * z;
    for (int c = 0; c < channels; ++c) {
        for (int iz = -1; iz <= 1; ++iz)
        for (int iy = -1; iy <= 1; ++iy)
        for (int ix = -1; ix <= 1; ++ix) {
            const int sx = ix * dx, a = sx < 0 ? -sx : 0, b = sx > 0 ? x-sx : x;
            memset(out, 0, (size_t)n * sizeof(float));
            for (int k = 0; k < z; ++k) {
                if (k+iz < 0 || k+iz >= z) continue;
                for (int j = 0; j < y; ++j) {
                    int row = j + iy * dy;
                    if (row < 0 || row >= y) continue;
                    const float *source = image + c*n + ((k+iz)*y+row)*x + (a+sx);
                    memcpy(out + (k*y+j)*x + a, source, (size_t)(b-a)*sizeof(float));
                }
            }
            out += n;
        }
    }
}

static void sigmoid(const float *logits, float *out, int n) {
#if defined(E5_SLEEF)
    const float32x4_t ones = vdupq_n_f32(1.0f);
    for (int j=0; j<n; j+=4) {
        float32x4_t a = vnegq_f32(vld1q_f32(logits+j));
        float32x4_t denom = vaddq_f32(ones,Sleef_expf4_u10(a));
        vst1q_f32(out+j,vdivq_f32(ones,denom));
    }
#else
    for (int j=0; j<n; ++j) out[j] = 1.0f/(1.0f+expf(-logits[j]));
#endif
}

static int forward(const float *input, int64_t nx, int64_t ny, int64_t nz,
                   const float *const *w, float *output, float *trace) {
    if (input==NULL || w==NULL || output==NULL) return 1;
    if (!supported(nx,ny,nz)) return 2;
    for (int i=0; i<10; ++i) if (w[i]==NULL) return 3;
    const int n=(int)(nx*ny*nz);
    const int dy[4]={1,1,2,2}, dx[4]={1,2,4,8};
    float *buffer=malloc((size_t)n*(16*27+32)*sizeof(float));
    if (buffer==NULL) return 4;
    const float one=1.f;
    const float *prev=input;
    for (int i=0; i<5; ++i) {
        const int ci=i==0 ? 13:16, co=i==4 ? 1:16;
        const int k=ci*(i==4 ? 1:27);
        float *next=buffer+n*(16*27+16*(i%2));
        const float *columns=prev;
        if (i!=4) {
            patches(buffer,prev,(int)nx,(int)ny,(int)nz,ci,dy[i],dx[i]);
            columns=buffer;
        }
        for (int c=0;c<co;++c)
            for (int t=0;t<n;++t) next[c*n+t]=w[2*i+1][c];
        sgemm_("N","N",&n,&co,&k,&one,columns,&n,w[2*i],&k,&one,next,&n);
        if (trace!=NULL) {
            memcpy(trace,next,(size_t)(co*n)*sizeof(float));
            trace+=co*n;
        }
        for (int t=0;t<n*co;++t) {
            if (!isfinite(next[t])) { free(buffer); return 5; }
            if (i<4 && next[t]<0.f) next[t]=0.f;
        }
        prev=next;
    }
    sigmoid(prev,output,n);
    free(buffer);
    return 0;
}

int context_cpu(const float *input, int64_t nx, int64_t ny, int64_t nz,
                const float *const *w, float *output) {
    return forward(input,nx,ny,nz,w,output,NULL);
}

#if defined(E5_TRACE)
int context_layers(const float *input, int64_t nx, int64_t ny, int64_t nz,
                   const float *const *w, float *output, float *trace) {
    return forward(input,nx,ny,nz,w,output,trace);
}
#endif
