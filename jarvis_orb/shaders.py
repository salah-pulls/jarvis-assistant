"""Todos los shaders GLSL 3.30 core del orbe."""

# --------------------------------------------------------------------------- triángulo a pantalla completa
VERT_FULLSCREEN = """
#version 330 core
out vec2 vUV;
void main() {
    vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
    vUV = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""

# --------------------------------------------------------------------------- ORBE de plasma
FRAG_ORB = """
#version 330 core
in vec2 vUV;
out vec4 outColor;

uniform vec2  u_res;
uniform float u_flow;      // tiempo de evolución del plasma (acelera con la energía)
uniform float u_radius;
uniform float u_breath;    // latido, aprox. [-1, 1]
uniform float u_distort;
uniform float u_audio;
uniform float u_glow;
uniform float u_core;
uniform vec3  u_colA;
uniform vec3  u_colB;

float hash13(vec3 p3) {
    p3 = fract(p3 * 0.1031);
    p3 += dot(p3, p3.zyx + 31.32);
    return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(mix(hash13(i),                 hash13(i + vec3(1,0,0)), f.x),
            mix(hash13(i + vec3(0,1,0)),   hash13(i + vec3(1,1,0)), f.x), f.y),
        mix(mix(hash13(i + vec3(0,0,1)),   hash13(i + vec3(1,0,1)), f.x),
            mix(hash13(i + vec3(0,1,1)),   hash13(i + vec3(1,1,1)), f.x), f.y),
        f.z);
}

float fbm(vec3 p) {
    float a = 0.5, s = 0.0;
    for (int i = 0; i < 4; i++) {
        s += a * vnoise(p);
        p = p * 2.03 + vec3(11.7, 3.1, 7.3);
        a *= 0.5;
    }
    return s / 0.9375;
}

void main() {
    vec2 uv = (vUV * 2.0 - 1.0) * vec2(u_res.x / u_res.y, 1.0);
    vec2 p  = uv / u_radius;
    float r = length(p);
    vec2 dir = p / max(r, 1e-4);

    // --- Contorno deformado: ruido sobre la circunferencia + latido ---------------------
    float wobA = fbm(vec3(dir * 1.3, u_flow * 0.55)) - 0.5;
    float wobB = vnoise(vec3(dir * 3.1, u_flow * 1.2 + 9.0)) - 0.5;
    float wob  = wobA + wobB * 0.45;
    float edge = 1.0 + u_breath * 0.08 + wob * u_distort * (0.55 + 0.7 * u_audio);
    edge = clamp(edge, 0.6, 1.7);
    float rn = r / edge;                       // radio normalizado respecto al borde vivo

    vec3 col = vec3(0.0);
    if (rn < 2.6) {
        // --- Plasma interior con domain warping -----------------------------------------
        vec3 q = vec3(p * 1.25, u_flow * 0.35);
        vec2 w = vec2(fbm(q), fbm(q + vec3(5.2, 1.3, 2.1)));
        float plasma = fbm(vec3(p * 1.6 + (w - 0.5) * 2.4, u_flow * 0.5));
        float ridge  = pow(1.0 - abs(plasma * 2.0 - 1.0), 3.0);   // filamentos brillantes

        float body  = 1.0 - smoothstep(0.1, 1.02, rn);
        float inner = 1.0 - smoothstep(0.85, 1.15, rn);
        float rim   = smoothstep(0.6, 1.0, rn) * (1.0 - smoothstep(0.96, 1.2, rn));
        float core  = exp(-rn * rn * 9.0) * (1.0 + 0.3 * u_breath + 0.5 * u_audio) * u_core;

        vec3 base = mix(u_colA, u_colB, smoothstep(0.25, 0.8, plasma));
        col += base  * (0.12 + 0.75 * plasma * plasma) * body * inner;
        col += u_colB * ridge * body * inner * 0.55;
        col += u_colA * rim * (0.5 + 1.2 * ridge) * 0.9;               // luz de borde (fresnel falso)
        col += mix(u_colB, vec3(1.0), 0.65) * core * 1.3;              // núcleo caliente
    }

    // --- Halo suave exterior (el bloom hará el resto) ------------------------------------
    float halo = exp(-max(rn - 0.8, 0.0) * 3.0) * 0.22 * u_glow;
    col += u_colA * halo * (1.0 + u_audio);

    outColor = vec4(col, 1.0);
}
"""

# --------------------------------------------------------------------------- PARTÍCULAS (point sprites)
VERT_PARTICLE = """
#version 330 core
layout(location = 0) in vec2  aPos;
layout(location = 1) in float aSize;
layout(location = 2) in float aAlpha;
layout(location = 3) in float aMix;
uniform float u_aspect;
out float vAlpha;
out float vMix;
void main() {
    gl_Position  = vec4(aPos.x / u_aspect, aPos.y, 0.0, 1.0);
    gl_PointSize = aSize;
    vAlpha = aAlpha;
    vMix   = aMix;
}
"""

FRAG_PARTICLE = """
#version 330 core
in float vAlpha;
in float vMix;
out vec4 outColor;
uniform vec3  u_colA;
uniform vec3  u_colB;
uniform float u_gain;
void main() {
    vec2 c = gl_PointCoord * 2.0 - 1.0;
    float d2 = dot(c, c);
    if (d2 > 1.0) discard;
    float g    = exp(-d2 * 4.5);              // halo gaussiano
    float core = exp(-d2 * 18.0);             // punto caliente
    vec3 col = mix(u_colA, u_colB, vMix) * g + vec3(1.0) * core * 0.7;
    outColor = vec4(col * vAlpha * u_gain, 1.0);
}
"""

# --------------------------------------------------------------------------- ESTELAS: desvanecer y copiar
FRAG_FADE = """
#version 330 core
in vec2 vUV;
out vec4 outColor;
uniform float u_decay;
void main() { outColor = vec4(u_decay); }   // se usa con blend (ZERO, SRC_COLOR): dst *= decay
"""

FRAG_BLIT = """
#version 330 core
in vec2 vUV;
out vec4 outColor;
uniform sampler2D u_tex;
uniform float u_gain;
void main() { outColor = vec4(texture(u_tex, vUV).rgb * u_gain, 1.0); }
"""

# --------------------------------------------------------------------------- BLOOM (down/up sampling estilo Jimenez)
FRAG_DOWN = """
#version 330 core
in vec2 vUV;
out vec4 outColor;
uniform sampler2D u_tex;
uniform vec2  u_texel;        // 1 / tamaño de la textura origen
uniform int   u_prefilter;    // 1 en el primer paso: aplica umbral suave
uniform float u_threshold;
uniform float u_knee;

vec3 T(vec2 o) { return texture(u_tex, vUV + o * u_texel).rgb; }

void main() {
    vec3 a = T(vec2(-2, 2)), b = T(vec2(0, 2)),  c = T(vec2(2, 2));
    vec3 d = T(vec2(-2, 0)), e = T(vec2(0, 0)),  f = T(vec2(2, 0));
    vec3 g = T(vec2(-2,-2)), h = T(vec2(0,-2)),  i = T(vec2(2,-2));
    vec3 j = T(vec2(-1, 1)), k = T(vec2(1, 1)),  l = T(vec2(-1,-1)), m = T(vec2(1,-1));
    vec3 col = e * 0.125 + (a + c + g + i) * 0.03125 + (b + d + f + h) * 0.0625 + (j + k + l + m) * 0.125;

    if (u_prefilter == 1) {
        float br   = max(col.r, max(col.g, col.b));
        float soft = clamp(br - u_threshold + u_knee, 0.0, 2.0 * u_knee);
        soft = soft * soft / (4.0 * u_knee + 1e-5);
        float contrib = max(soft, br - u_threshold) / max(br, 1e-5);
        col *= contrib;
    }
    outColor = vec4(col, 1.0);
}
"""

FRAG_UP = """
#version 330 core
in vec2 vUV;
out vec4 outColor;
uniform sampler2D u_tex;
uniform vec2  u_texel;        // 1 / tamaño de la textura origen (la más pequeña)
uniform float u_radius;

vec3 T(vec2 o) { return texture(u_tex, vUV + o * u_texel * u_radius).rgb; }

void main() {
    vec3 col = T(vec2(0, 0)) * 4.0
             + (T(vec2(0, 1)) + T(vec2(-1, 0)) + T(vec2(1, 0)) + T(vec2(0, -1))) * 2.0
             + (T(vec2(-1, 1)) + T(vec2(1, 1)) + T(vec2(-1, -1)) + T(vec2(1, -1)));
    outColor = vec4(col / 16.0, 1.0);        // se suma sobre el nivel superior (blend ONE, ONE)
}
"""

# --------------------------------------------------------------------------- COMPOSICIÓN FINAL
FRAG_COMPOSITE = """
#version 330 core
in vec2 vUV;
out vec4 outColor;
uniform sampler2D u_scene;
uniform sampler2D u_bloom;
uniform float u_bloom_strength;
uniform float u_exposure;
uniform float u_time;
uniform vec2  u_res;
uniform float u_transparent;

vec3 aces(vec3 x) {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void main() {
    vec3 c = texture(u_scene, vUV).rgb;
    vec3 b = texture(u_bloom, vUV).rgb;
    c += b * u_bloom_strength;
    c *= u_exposure;
    c = aces(c);
    c = pow(c, vec3(1.0 / 2.2));

    if (u_transparent > 0.5) {
        // Fondo transparente: alfa = brillo (luz aditiva) y color PREMULTIPLICADO (lo que espera DWM).
        float a = max(c.r, max(c.g, c.b));
        float gate = smoothstep(0.015, 0.05, a);   // corta la neblina casi invisible: no se ve el rectángulo
        c *= gate;
        a = max(c.r, max(c.g, c.b));
        outColor = vec4(c, a);
    } else {
        c += (hash12(vUV * u_res + fract(u_time)) - 0.5) / 255.0;
        outColor = vec4(c, 1.0);
    }
}
"""
