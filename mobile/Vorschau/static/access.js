(()=>{
  function matrix(data){
    const path=data.map((line,y)=>Array.from(line,(b,x)=>b==="1"?`M${x+4} ${y+4}h1v1h-1z`:"").join("")).join("");
    return `<svg role="img" aria-label="Einmaliger QR-Testcode" viewBox="0 0 37 37" width="259" height="259" style="max-width:100%;height:auto;align-self:center;justify-self:center" shape-rendering="crispEdges">
      <rect width="37" height="37" fill="white"/><path fill="#000" d="${path}"/></svg>`;
  }
  window.modules.access={matrix};
})();
