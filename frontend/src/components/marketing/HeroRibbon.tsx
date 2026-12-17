"use client";

import { useEffect, useRef } from "react";
import { Mesh, Program, Renderer, Triangle } from "ogl";

const vertex = /* glsl */ `
  attribute vec2 position;
  attribute vec2 uv;
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position, 0.0, 1.0);
  }
`;

const fragment = /* glsl */ `
  precision highp float;
  varying vec2 vUv;
  uniform float uTime;
  uniform float uNarrow;

  float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
  }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
               mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
  }

  // One translucent silk sheet. s runs along the ribbon, d across it (-1..1).
  vec4 sheet(float s, float d, vec3 a, vec3 b, float seed) {
    float t = uTime;
    float edge = smoothstep(1.0, 0.72, abs(d));
    float warp = noise(vec2(s * 2.2 + seed, d * 1.3 - t * 0.05));
    float strands = noise(vec2((d + warp * 0.35) * 38.0 + seed, s * 1.6 - t * 0.08));
    float fine = noise(vec2((d + warp * 0.3) * 120.0, s * 2.0 + seed));
    float fold = 0.5 + 0.5 * sin(d * 2.4 + s * 3.2 + t * 0.22 + seed);
    vec3 col = mix(a, b, fold);
    col *= 0.72 + 0.42 * strands + 0.16 * fine;
    return vec4(col, edge * (0.55 + 0.4 * fold));
  }

  void main() {
    float t = uTime;
    float x = vUv.x, y = 1.0 - vUv.y;

    float s, c, w, across;
    if (uNarrow < 0.5) {
      s = y;
      across = x;
      c = 0.74 + 0.25 * pow(s, 1.7) + 0.025 * sin(s * 4.0 + t * 0.28);
      w = mix(0.25, 0.075, smoothstep(0.0, 1.0, s));
    } else {
      s = x;
      across = y;
      c = mix(0.99, 0.72, pow(s, 1.25)) + 0.018 * sin(s * 4.5 + t * 0.28);
      w = mix(0.10, 0.185, s);
    }

    vec3 col = vec3(0.0);
    vec4 l;

    float d1 = (across - c + w * 0.45) / (w * 0.95);
    l = sheet(s, d1, vec3(0.031, 0.20, 0.27), vec3(0.055, 0.455, 0.565), 1.7);
    col = mix(col, l.rgb, l.a);

    float d2 = (across - c - w * 0.42 - 0.018 * sin(s * 5.0 - t * 0.2)) / (w * 0.9);
    l = sheet(s, d2, vec3(0.145, 0.388, 0.922), vec3(0.024, 0.714, 0.831), 5.3);
    col = mix(col, l.rgb, l.a);

    float d3 = (across - c - 0.022 * sin(s * 3.4 + t * 0.25)) / (w * 0.68);
    l = sheet(s, d3, vec3(0.133, 0.827, 0.933), vec3(0.647, 0.953, 0.988), 9.1);
    col = mix(col, l.rgb, l.a * 0.88);

    gl_FragColor = vec4(col, 1.0);
  }
`;

export default function HeroRibbon({ className = "" }: { className?: string }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = host.current;
    if (!el) return;

    let renderer: Renderer;
    try {
      renderer = new Renderer({ dpr: Math.min(window.devicePixelRatio, 1.75), alpha: false });
      if (!renderer.gl) return;
    } catch {
      return; // No WebGL: the hero still reads fine on plain black.
    }

    const gl = renderer.gl;
    const canvas = gl.canvas as HTMLCanvasElement;
    canvas.style.cssText = "display:block;width:100%;height:100%";
    el.appendChild(canvas);

    const program = new Program(gl, {
      vertex,
      fragment,
      uniforms: { uTime: { value: 0 }, uNarrow: { value: 0 } },
    });
    const mesh = new Mesh(gl, { geometry: new Triangle(gl), program });
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");

    const draw = (ms: number) => {
      program.uniforms.uTime.value = reduced.matches ? 0 : ms / 1000;
      renderer.render({ scene: mesh });
    };

    let frame = 0;
    let visible = true;
    const loop = (ms: number) => {
      draw(ms);
      frame = requestAnimationFrame(loop);
    };
    const sync = () => {
      cancelAnimationFrame(frame);
      if (visible && !reduced.matches) frame = requestAnimationFrame(loop);
      else draw(0);
    };

    const resize = new ResizeObserver(() => {
      renderer.setSize(el.clientWidth, el.clientHeight);
      canvas.style.width = "100%";
      canvas.style.height = "100%";
      program.uniforms.uNarrow.value = window.innerWidth < 1024 ? 1 : 0;
      draw(performance.now());
    });
    resize.observe(el);

    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      sync();
    });
    io.observe(el);
    reduced.addEventListener("change", sync);

    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      io.disconnect();
      reduced.removeEventListener("change", sync);
      canvas.remove();
      gl.getExtension("WEBGL_lose_context")?.loseContext();
    };
  }, []);

  return <div ref={host} aria-hidden className={className} />;
}
