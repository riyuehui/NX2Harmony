#version 450

invariant gl_Position;

layout(set = 0, binding = 1, std140) uniform vp_c3
{
    vec4 _m0[4096];
} vp_c3_1;

layout(location = 1) out vec4 _22;
layout(location = 2) out vec4 _24;
layout(location = 0) in vec4 _27;
layout(location = 1) in vec4 _29;
layout(location = 2) in vec4 _31;

void main()
{
    gl_PointSize = 1.0;
    gl_Position.x = 0.0;
    gl_Position.y = 0.0;
    gl_Position.z = 0.0;
    gl_Position.w = 1.0;
    _22.x = 0.0;
    _22.y = 0.0;
    _22.z = 0.0;
    _22.w = 1.0;
    _24.x = 0.0;
    _24.y = 0.0;
    _24.z = 0.0;
    _24.w = 1.0;
    float _145 = _27.y * vp_c3_1._m0[1].x;
    float _151 = _27.y * vp_c3_1._m0[1].y;
    float _166 = fma(_27.x, vp_c3_1._m0[0].x, _145);
    float _172 = _27.y * vp_c3_1._m0[1].z;
    _22.x = _29.x * vp_c3_1._m0[4].x;
    float _183 = fma(_27.z, vp_c3_1._m0[2].x, _166);
    _22.y = _29.y * vp_c3_1._m0[4].y;
    float _190 = fma(_27.x, vp_c3_1._m0[0].z, _172);
    float _199 = fma(_27.x, vp_c3_1._m0[0].y, _151);
    _22.z = _29.z * vp_c3_1._m0[4].z;
    float _205 = _27.y * vp_c3_1._m0[1].w;
    float _210 = fma(_27.z, vp_c3_1._m0[2].z, _190);
    _22.w = _29.w * vp_c3_1._m0[4].w;
    float _226 = fma(_27.x, vp_c3_1._m0[0].w, _205);
    _24.x = _31.x * vp_c3_1._m0[7].x;
    float _233 = fma(_27.z, vp_c3_1._m0[2].y, _199);
    float _242 = fma(_27.w, vp_c3_1._m0[3].x, _183);
    _24.y = _31.y * vp_c3_1._m0[7].y;
    float _249 = fma(_27.z, vp_c3_1._m0[2].w, _226);
    gl_Position.x = _242;
    float _256 = fma(_27.w, vp_c3_1._m0[3].y, _233);
    float _261 = fma(_27.w, vp_c3_1._m0[3].z, _210);
    gl_Position.y = _256;
    float _268 = fma(_27.w, vp_c3_1._m0[3].w, _249);
    gl_Position.z = _261;
    gl_Position.w = _268;
}

