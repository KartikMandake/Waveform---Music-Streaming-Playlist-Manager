import { useEffect, useRef, useState } from 'react';
import { bandEnergy } from './player';
import { interpolateColor, paletteForMood, type MoodPoint } from './palette';

const vertex = `#version 300 es
in vec2 position;
void main(){gl_Position=vec4(position,0.,1.);}`;
const fragment = `#version 300 es
precision highp float;
out vec4 color;
uniform vec2 u_resolution;
uniform float u_time,u_bass,u_mid,u_high;
uniform vec3 u_colorA,u_colorB,u_colorC;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);}
float fbm(vec2 p){float n=0.,a=.5;for(int i=0;i<4;i++){n+=a*noise(p);p=p*2.02+vec2(5.2,1.3);a*=.5;}return n;}
void main(){
 vec2 uv=gl_FragCoord.xy/u_resolution;
 float t=u_time*.15;
 vec3 c=mix(u_colorA*.18,u_colorB*.12,uv.x);
 for(int i=0;i<3;i++){
  float layer=float(i);
  float n=fbm(vec2(uv.x*3.+layer*2.,t*.55+layer));
  float wave=.40+sin(uv.x*5.+t+layer*.8)*(.10+u_bass*.14)+(n-.5)*.30+layer*.10;
  float d=abs(uv.y-wave);
  float glow=exp(-d*(12.+layer*5.))*(.32+u_mid*.5);
  float ribbon=exp(-d*85.)*(.16+u_high*.35);
  c+=mix(u_colorB,u_colorC,layer/2.)*(glow+ribbon)*(.5+uv.x*.6);
 }
 c*=smoothstep(0.,.6,uv.x)*.8+.2;
 color=vec4(c,1.);
}`;

export default function Visualizer({ mood }: { mood: MoodPoint }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const target = useRef(paletteForMood(mood));
  const [fallback, setFallback] = useState(false);
  const [generation, setGeneration] = useState(0);
  const { valence, energy } = mood;
  useEffect(() => { target.current = paletteForMood({ valence, energy }); }, [valence, energy]);
  useEffect(() => {
    const element = canvas.current!;
    const gl = element.getContext('webgl2', { alpha: false, antialias: false, powerPreference: 'low-power' });
    if (!gl) { setFallback(true); return; }
    let program: WebGLProgram | null = null;
    const shaders: WebGLShader[] = [];
    let buffer: WebGLBuffer | null = null;
    let frame = 0, visible = true, last = 0, drawn = 0, total = 0;
    let current = target.current.map(color => [...color] as typeof color), from = current, destination = target.current;
    let changed = performance.now();
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    try {
      for (const [kind, code] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]] as const) {
        const shader = gl.createShader(kind)!; shaders.push(shader); gl.shaderSource(shader, code); gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error('Shader unavailable');
      }
      program = gl.createProgram()!; shaders.forEach(shader => gl.attachShader(program!, shader)); gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error('Program unavailable');
      gl.useProgram(program); buffer = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,1,-1,-1,1,-1,1,1,-1,1,1]), gl.STATIC_DRAW);
      const position = gl.getAttribLocation(program, 'position'); gl.enableVertexAttribArray(position); gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
      const uniform = (name: string) => gl.getUniformLocation(program!, name);
      const locations = Object.fromEntries(['u_resolution','u_time','u_bass','u_mid','u_high','u_colorA','u_colorB','u_colorC'].map(name => [name, uniform(name)]));
      const render = (now: number) => {
        frame = 0;
        if (!visible || document.hidden || gl.isContextLost()) return;
        if (!motion.matches && last && now - last < 15) { frame = requestAnimationFrame(render); return; }
        if (last) { total += now - last; drawn++; }
        last = now;
        if (target.current !== destination) { from = current; destination = target.current; changed = now; }
        current = motion.matches ? destination : destination.map((color, index) => interpolateColor(from[index], color, Math.min(1, (now - changed) / 1500)));
        const scale = Math.min(devicePixelRatio || 1, 1.5);
        const width = Math.min(1600, Math.round(element.clientWidth * scale)), height = Math.round(element.clientHeight * scale);
        if (element.width !== width || element.height !== height) { element.width = width; element.height = height; }
        gl.viewport(0,0,width,height); gl.uniform2f(locations.u_resolution,width,height);
        gl.uniform1f(locations.u_time,motion.matches ? 0 : now / 1000);
        const energy = motion.matches ? { bass: 0, mid: 0, high: 0 } : bandEnergy();
        gl.uniform1f(locations.u_bass,energy.bass); gl.uniform1f(locations.u_mid,energy.mid); gl.uniform1f(locations.u_high,energy.high);
        ['u_colorA','u_colorB','u_colorC'].forEach((name,index) => gl.uniform3fv(locations[name],current[index]));
        gl.drawArrays(gl.TRIANGLES,0,6);
        element.dataset.frames = String(drawn); element.dataset.fps = total ? String(Math.round(drawn * 1000 / total)) : '0';
        element.dataset.motion = motion.matches ? 'reduced' : 'animated'; element.dataset.renderer = 'webgl2';
        if (!motion.matches) frame = requestAnimationFrame(render);
      };
      const resume = () => { last = 0; if (!frame) frame = requestAnimationFrame(render); };
      const observer = new IntersectionObserver(entries => { visible = entries[0].isIntersecting; if (visible) resume(); else { cancelAnimationFrame(frame); frame = 0; } }); observer.observe(element);
      const resize = new ResizeObserver(resume); resize.observe(element);
      motion.addEventListener('change', resume); document.addEventListener('visibilitychange', resume);
      const lost = (event: Event) => { event.preventDefault(); cancelAnimationFrame(frame); frame = 0; setFallback(true); };
      const restored = () => { setFallback(false); setGeneration(value => value + 1); };
      element.addEventListener('webglcontextlost', lost); element.addEventListener('webglcontextrestored', restored);
      // A static reduced-motion frame also updates when a palette changes.
      const update = setInterval(() => { if (motion.matches && target.current !== destination) resume(); }, 200);
      setFallback(false); resume();
      return () => {
        cancelAnimationFrame(frame); clearInterval(update); observer.disconnect(); resize.disconnect();
        motion.removeEventListener('change',resume); document.removeEventListener('visibilitychange',resume);
        element.removeEventListener('webglcontextlost',lost); element.removeEventListener('webglcontextrestored',restored);
        gl.deleteBuffer(buffer); gl.deleteProgram(program); shaders.forEach(shader => gl.deleteShader(shader));
      };
    } catch {
      gl.deleteBuffer(buffer); if (program) gl.deleteProgram(program); shaders.forEach(shader => gl.deleteShader(shader)); setFallback(true);
    }
  }, [generation]);
  const colors = paletteForMood(mood).map(color => color.map(channel => Math.round(channel * 255)).join(' '));
  return <div className={`aurora ${fallback ? 'aurora-fallback' : ''}`} aria-hidden='true' style={{ background: `radial-gradient(ellipse at 75% 60%, rgb(${colors[1]} / 53%), transparent 65%),linear-gradient(120deg,rgb(${colors[0]}),#0c1717)` }}><canvas ref={canvas} data-renderer={fallback ? 'fallback' : undefined} /></div>;
}
