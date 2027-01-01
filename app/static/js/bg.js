// Background: a turning planet seen from orbit, drawn on the GPU, capped at 60fps.
(() => {
  addEventListener('pointermove', e => {
    const c = e.target.closest?.('.tile,.card');
    if (c) { const b = c.getBoundingClientRect(); c.style.setProperty('--mx', e.clientX - b.x + 'px'); c.style.setProperty('--my', e.clientY - b.y + 'px'); }
  });
  if (document.getElementById('guessmap')) return;
  const c = document.createElement('canvas'); c.id = 'space';
  const gl = c.getContext('webgl'); if (!gl) return;
  document.body.prepend(c);
  const prog = gl.createProgram();
  const add = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(prog, s); };
  add(gl.VERTEX_SHADER, 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}');
  add(gl.FRAGMENT_SHADER, `precision highp float;uniform vec2 r,m;uniform float t,lt;
float h(vec3 p){return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453);}
float n(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);vec2 o=vec2(1,0);
return mix(mix(mix(h(i),h(i+o.xyy),f.x),mix(h(i+o.yxy),h(i+o.xxy),f.x),f.y),mix(mix(h(i+o.yyx),h(i+o.xyx),f.x),mix(h(i+o.yxx),h(i+o.xxx),f.x),f.y),f.z);}
float fbm(vec3 p){float a=.5,s=0.;for(int k=0;k<5;k++){s+=a*n(p);p*=2.03;a*=.5;}return s;}
void main(){vec2 uv=(gl_FragCoord.xy*2.-r)/min(r.x,r.y);
vec3 col=mix(vec3(.02,.02,.09),vec3(.07,.05,.22),uv.y*.5+.5);
float au=fbm(vec3(uv.x*1.6+t*.04,uv.y*4.+sin(uv.x*2.+t*.1),t*.03));
col+=mix(vec3(.05,.7,.5),vec3(.5,.2,.9),uv.x*.4+.5)*smoothstep(.48,.85,au)*smoothstep(-.3,.9,uv.y)*.7;
float s=h(vec3(floor(gl_FragCoord.xy/2.),1.));col+=step(.996,s)*(.5+.5*sin(t*2.+s*900.));
vec2 q=uv-vec2(.55,-1.05)-m*.05;float R=1.45,d=length(q)/R;
if(d<1.){vec3 N=vec3(q/R,sqrt(1.-d*d));float a=t*.04;vec3 p=vec3(N.x*cos(a)+N.z*sin(a),N.y,N.z*cos(a)-N.x*sin(a));
float land=smoothstep(.5,.52,fbm(p*2.4));
vec3 e=mix(mix(vec3(.01,.12,.35),vec3(.03,.35,.6),fbm(p*4.)),mix(vec3(.08,.42,.18),vec3(.72,.56,.3),smoothstep(.35,.65,fbm(p*5.))),land);
float cl=smoothstep(.5,.78,fbm(p*3.4+t*.015));e=mix(e,vec3(1.),cl*.85);
float sun=smoothstep(-.15,.6,dot(N,normalize(vec3(-.55,.6,.5))));
col=e*(sun*1.15+.07)+vec3(1.,.68,.25)*land*step(.7,n(p*48.))*(1.-sun)*(1.-cl)+vec3(.2,.55,1.)*pow(d,5.);}
else{if(lt>.5)col=mix(vec3(.55,.8,1.),vec3(.95,.98,1.),smoothstep(.45,.8,fbm(vec3(uv*1.5+vec2(t*.03,0.),1.))));
col+=vec3(.25,.55,1.)*exp(-(d-1.)*13.);}
for(int k=0;k<3;k++){float f=float(k),an=f*.9-.7;vec2 o=mat2(cos(an),sin(an),-sin(an),cos(an))*q;
float ring=abs(length(o/vec2(1.,.3+.08*f))-R*(1.12+.07*f)),head=fract(atan(o.y,o.x)/6.2832-t*(.07+.025*f));
col+=(k==0?vec3(1.,.4,.3):k==1?vec3(1.,.8,.3):vec3(.3,1.,.85))*exp(-ring*120.)*pow(head,5.)*1.4;}
gl_FragColor=vec4(col,1.);}`);
  gl.linkProgram(prog); gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const u = k => gl.getUniformLocation(prog, k), R = u('r'), M = u('m'), T = u('t'), L = u('lt');
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let mx = 0, my = 0, x = 0, y = 0, last = 0;
  addEventListener('pointermove', e => { mx = e.clientX / innerWidth * 2 - 1; my = 1 - e.clientY / innerHeight * 2; });
  function draw(now = 0) {
    if (!calm) requestAnimationFrame(draw);
    if (now && now - last < 15.5) return;
    last = now;
    const w = innerWidth * .7 | 0, h = innerHeight * .7 | 0;
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; gl.viewport(0, 0, w, h); }
    x += (mx - x) * .05; y += (my - y) * .05;
    gl.uniform2f(R, w, h); gl.uniform2f(M, x, y);
    gl.uniform1f(T, (Date.now() / 1000) % 3600);   // wall clock, so pages join seamlessly
    gl.uniform1f(L, document.documentElement.dataset.theme === 'light' ? 1 : 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  draw();
})();
