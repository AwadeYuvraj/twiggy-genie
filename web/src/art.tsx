// Every dish is drawn as a steel plate in SVG, because the dataset has no photos. The same name always looks the same.
import { memo } from 'react'

export function dishSvg(base: string): string {
 let h=7;for(const c of base)h=(h*31+c.charCodeAt(0))>>>0;const rnd=()=>(h=(h*1103515245+12345)>>>0)/4294967296;
 const c=(x: number|string,y: number|string,r: number,f: string,o='')=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${f}" ${o}/>`,el=(x: number|string,y: number|string,a: number,b: number,f: string,t=0)=>`<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}" fill="${f}" transform="rotate(${t} ${x} ${y})"/>`;
 const scatter=(n: number,R: number,cols: string[],s=2.4)=>Array.from({length:n},()=>{const a=rnd()*6.28,r=Math.sqrt(rnd())*R;return el((50+Math.cos(a)*r).toFixed(1),(50+Math.sin(a)*r).toFixed(1),s,s*.55,cols[Math.floor(rnd()*cols.length)],Math.floor(rnd()*180))}).join('');
 const katori=(x: number,y: number,f: string)=>c(x,y,10,'url(#st)')+c(x,y,8,f),leaf='<path d="M50 14C74 18 84 38 82 56 78 76 62 86 46 85 26 82 15 66 17 46 20 28 34 15 50 14Z" fill="#2f7d47"/><path d="M50 14Q46 50 46 85" stroke="#62a873" fill="none"/>';
 const bowl=(f: string,g: string)=>c(50,50,31,g)+c(50,50,28,f),cubes=(f: string)=>Array.from({length:7},(_,i)=>`<rect x="${(44+Math.cos(i*.9)*16*(i?1:0)).toFixed(1)}" y="${(44+Math.sin(i*.9)*16*(i?1:0)).toFixed(1)}" width="11" height="10" rx="2" fill="${f}" transform="rotate(${i*23} 50 50)"/>`).join(''),green=scatter(9,24,['#3f8f3a','#69b04f'],1.8);
 const F: [RegExp, () => string][]=[[/dosa/i,()=>leaf+'<path d="M20 60 76 24q8 4 6 13L30 74q-12-2-10-14Z" fill="#d18a2c"/><path d="M24 62 78 29M27 68 80 34" stroke="#a8641a" stroke-width="1.4"/>'+katori(36,34,'#f4f1e6')+katori(68,68,'#c4571e')],
 [/idli/i,()=>leaf+el(38,44,15,11,'#fbfaf4')+el(60,40,15,11,'#f3f1e8')+el(48,61,15,11,'#fdfcf8')+katori(73,64,'#c4571e')],
 [/medu/i,()=>leaf+[[37,42],[62,44],[48,64]].map(([x,y])=>c(x,y,13,'#b9732a')+c(x,y,4,'#2f7d47')).join('')],
 [/noodle/i,()=>bowl('#e0ae52','#8f3b1b')+Array.from({length:11},(_,i)=>`<path d="M${26+i*2} ${32+i*3}q12 ${8-i} 24 0t${20-i} 4" stroke="${i%2?'#f3cd7c':'#c98a2c'}" stroke-width="2.6" fill="none"/>`).join('')+scatter(12,20,['#d8432b','#4f9a45'])],
 [/biryani|rice|khichdi|upma/i,()=>c(50,50,30,/lemon|khichdi/i.test(base)?'#efc540':/jeera|upma/i.test(base)?'#f5edd6':/schez|egg f/i.test(base)?'#dd9250':'#e5b054')+scatter(80,28,['#fff6dc','#f8d785','#d98a24','#fdf0c4'])+(/chicken|mutton/i.test(base)?el(42,46,11,7,'#8a4520',20)+el(61,57,10,7,'#9c5227',-30):/egg/i.test(base)?el(43,47,9,7,'#fff')+c(43,47,4,'#f3a81c')+el(61,56,9,7,'#fff')+c(61,56,4,'#f3a81c'):/paneer/i.test(base)?cubes('#fbf3dc'):'')+green],
 [/paneer t/i,()=>c(50,50,30,'#5d9e4a')+scatter(26,27,['#8dc26b','#d8432b','#3c7d38'],5)+cubes('#ea9a3e')],
 [/paneer/i,()=>bowl(/chilli/i.test(base)?'#a52c17':'#d8632a','#8f3b1b')+cubes('#fbf1d8')+green],
 [/dal|butter ch|rogan|chettinad|prawn|crab|kung/i,()=>bowl(/dal/i.test(base)?'#6a3322':/butter/i.test(base)?'#de6a2c':'#a03a1c','#5a2415')+(/prawn/i.test(base)?[0,1,2,3].map(i=>`<path d="M42 40a10 10 0 1 1 6 16" stroke="#ffb18a" stroke-width="6" stroke-linecap="round" fill="none" transform="rotate(${i*90} 50 50)"/>`).join(''):/crab/i.test(base)?el(50,50,14,10,'#e8562e')+[-1,1].map(s=>`<path d="M${50+s*12} 46q${s*10}-10 ${s*4}-16M${50+s*13} 53q${s*10} 2 ${s*10} 12" stroke="#e8562e" stroke-width="4" fill="none" stroke-linecap="round"/>`).join(''):/dal/i.test(base)?'<path d="M38 50q12-14 24 0t-20 8" stroke="#fbeed2" stroke-width="3" fill="none"/>':el(42,44,10,7,'#c96a3a',20)+el(60,55,11,7,'#b85a2c',-20)+el(56,38,7,5,'#c96a3a'))+green],
 [/thali/i,()=>c(50,52,15,'#fbf5e4')+[['#d8632a',50,24],['#efc540',74,42],['#4f9a45',68,70],['#6a3322',33,71],['#f4f1e6',26,43]].map(([f,x,y])=>katori(x as number,y as number,f as string)).join('')],
 [/salad|sprout|bowl/i,()=>c(50,50,30,'#6fae55')+scatter(44,27,['#a5d17d','#3f8f3a','#e25a35','#f5c33b','#fbf3dc'],4.4)+(/chicken/i.test(base)?[38,48,58].map(y=>el(52,y,16,4,'#c07a3c',-18)).join(''):'')],
 [/gulab/i,()=>c(50,50,28,'#e9b469')+[[41,43],[60,43],[50,60]].map(([x,y])=>c(x,y,10.5,'#7a3114')+c(x-3,y-3,2.6,'#b5633a')).join('')],
 [/rasmalai|custard/i,()=>c(50,50,29,'#f9e39b')+(/ras/i.test(base)?[[40,45],[61,46],[50,62]].map(([x,y])=>c(x,y,9.5,'#fffaf0')).join(''):scatter(16,22,['#d8432b','#8dc26b','#7a2a55'],4))+scatter(12,24,['#6fae55','#d98a24'],1.6)],
 [/brownie|chikki/i,()=>[0,1,2].map(i=>`<rect x="${28+i*13}" y="${32+i*7}" width="22" height="20" rx="2" fill="${/brown/i.test(base)?'#4a2414':'#b9732a'}" stroke="${/brown/i.test(base)?'#6d3b22':'#e3a857'}" stroke-width="2" transform="rotate(${i*14-10} 50 50)"/>`).join('')],
 [/pani|bhel/i,()=>[[36,38],[56,34],[68,50],[60,68],[38,64],[50,51]].map(([x,y])=>c(x,y,10,'#d9a04a')+c(x,y,5,/pani/i.test(base)?'#4d7a33':'#8f3b1b')).join('')+green],
 [/roll|paratha|bhature/i,()=>c(47,48,26,'#e0ad63')+scatter(18,22,['#b5752d','#c98a3c'],3)+katori(72,68,/bhat/i.test(base)?'#8a4520':'#f4f1e6')],
 [/pav|dabeli/i,()=>[[38,44],[60,52]].map(([x,y])=>`<rect x="${x-13}" y="${y-12}" width="26" height="24" rx="8" fill="#d28d3e"/><rect x="${x-9}" y="${y-9}" width="18" height="9" rx="5" fill="#e9b469"/>`).join('')+katori(68,74,'#c4571e')],
 [/./,()=>el(50,50,27,13,'#c9762b',-24)+el(46,48,18,6,'#e39a47',-24)+scatter(9,20,['#8a4520'],2)+`<path d="M70 66a9 9 0 1 0 8-12Z" fill="#f2d84b"/>`]];
 return`<svg class="art" viewBox="0 0 100 100" aria-hidden="true">${c(50,50,49,'url(#st)')+c(50,50,41,'url(#in)')+F.find(f=>f[0].test(base))![1]()}</svg>`}

export const Art = memo(function Art({ dish }: { dish: string }) {
  return <span className="artbox" dangerouslySetInnerHTML={{ __html: dishSvg(dish) }} /> // our own drawing, no user text
})

/** Colours the drawings share. Rendered once, at the top of the page. */
export function ArtDefs() {
  return (
    <svg width="0" height="0" style={{ position: 'absolute' }} aria-hidden="true">
      <defs>
        <linearGradient id="st" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#fbfdfc" /><stop offset=".45" stopColor="#c3cdc9" />
          <stop offset=".6" stopColor="#eef3f1" /><stop offset="1" stopColor="#9eaba6" />
        </linearGradient>
        <radialGradient id="in"><stop offset=".7" stopColor="#dfe7e4" /><stop offset="1" stopColor="#b7c3be" /></radialGradient>
      </defs>
    </svg>
  )
}
