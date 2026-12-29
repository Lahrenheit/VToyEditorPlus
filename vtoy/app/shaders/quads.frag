#version 330 core
in vec2 vUV;
in vec4 vColor;
uniform sampler2D uTexture0;
out vec4 FragColor;
void main() { FragColor = texture(uTexture0, vUV) * vColor; }
