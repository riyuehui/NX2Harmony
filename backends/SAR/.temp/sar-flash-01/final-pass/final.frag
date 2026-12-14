#version 450

layout(set = 0, binding = 1) uniform sampler2D fp_t_tcb_8;

layout(location = 2) in vec4 _23;
layout(location = 1) in vec4 _25;
layout(location = 0) out vec4 _28;

void main()
{
    float _103 = 1.0 / gl_FragCoord.w;
    vec2 _114 = vec2(_103 * (_23.x * gl_FragCoord.w), _103 * (_23.y * gl_FragCoord.w));
    vec4 _121 = texture(fp_t_tcb_8, mix(_114, vec2(0.0), isnan(_114)));
    _28.x = _121.x * _25.x;
    _28.y = _121.y * _25.y;
    _28.z = _121.z * _25.z;
    _28.w = _121.w * _25.w;
}

