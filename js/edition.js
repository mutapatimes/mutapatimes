// Compose a portrait using the published photograph and the article's own attribution.
(() => {
  const hero = document.querySelector('.article-longform-hero-img');
  if (!hero || new URL(hero.src, location.href).origin !== location.origin) return;
  const text = selector => document.querySelector(selector)?.textContent.trim().replace(/\s+/g,' ') || '';
  const title = text('.article-longform-title');
  if (!title) return;
  const tools = document.createElement('div');
  tools.className = 'edition-tools';
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = 'Save story image';
  button.title = 'Download a 4 × 5 PNG for Instagram';
  tools.append(button);
  document.querySelector('.article-body')?.before(tools);
  button.onclick = async () => {
    button.disabled = true;
    try {
      const img = new Image();
      img.src = hero.src;
      await img.decode();
      const canvas = document.createElement('canvas');
      canvas.width = 1080;
      canvas.height = 1350;
      const ctx = canvas.getContext('2d');
      ctx.fillStyle = '#faf6f0';
      ctx.fillRect(0,0,1080,1350);
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = '#262635';
      ctx.font = 'italic bold 56px Georgia,serif';
      ctx.fillText('The Mutapa Times',540,66);
      ctx.fillStyle = '#b31a20';
      ctx.fillRect(48,119,984,4);
      function wrap(value) {
        const lines = [];
        for (const word of value.split(' ')) {
          const last = lines.length-1;
          if (last<0 || ctx.measureText(lines[last]+' '+word).width>960) lines.push(word);
          else lines[last]+=' '+word;
        }
        return lines;
      }
      let size=92, lines;
      do {
        ctx.font = (--size)+'px Georgia,serif';
        lines = wrap(title);
      } while (lines.length*size>355 && size>28);
      let y=162;
      ctx.fillStyle='#262635';
      for (const line of lines) {
        ctx.fillText(line,540,y+size/2,970);
        y+=size*1.05;
      }
      ctx.font='bold 28px Arial,sans-serif';
      ctx.fillStyle='#b31a20';
      const byline=['.article-longform-author','.article-longform-meta time'].map(text).filter(Boolean).join('   ·   ');
      ctx.fillText(byline,540,y+36,960);
      y+=84;
      const credit=text('.article-longform-credit');
      const partner=text('.article-partner-line');
      const bottom=1264-(credit?44:0)-(partner?48:0);
      const scale=Math.min(1080/img.width,(bottom-y)/img.height);
      const width=img.width*scale, height=img.height*scale;
      const top=y+(bottom-y-height)/2;
      ctx.drawImage(img,(1080-width)/2,top,width,height);
      ctx.fillStyle='#484550';
      ctx.font='24px Arial,sans-serif';
      if(credit) ctx.fillText(credit,540,top+height+28,976);
      if(partner) ctx.fillText(partner,540,1238,976);
      ctx.fillStyle='#262635';
      ctx.fillRect(48,1270,984,2);
      ctx.font='bold 28px Arial,sans-serif';
      ctx.fillText('mutapatimes.com',540,1309);
      const link=document.createElement('a');
      link.download=location.pathname.split('/').pop().replace(/\.html$/,'')+'.png';
      link.href=canvas.toDataURL('image/png');
      link.click();
    } catch {
      button.textContent='Image unavailable. Try again';
    } finally {
      button.disabled=false;
    }
  };
})();
