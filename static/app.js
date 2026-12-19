(()=>{
  const root=document.body;
  const theme=document.getElementById('theme-toggle');
  const saved=localStorage.getItem('shh-theme');
  if(saved==='dark')root.classList.add('dark');
  theme?.addEventListener('click',()=>{
    root.classList.toggle('dark');
    localStorage.setItem('shh-theme',root.classList.contains('dark')?'dark':'light');
  });

  const menu=document.getElementById('menu-toggle');
  const nav=document.getElementById('mobile-nav');
  menu?.addEventListener('click',()=>{
    const open=nav.classList.toggle('open');
    menu.setAttribute('aria-expanded',String(open));
    menu.setAttribute('aria-label',open?'Close menu':'Open menu');
  });

  const calc=document.getElementById('calculate-cost');
  calc?.addEventListener('click',()=>{
    const ids=['tuition','rent','food','transport-cost','other'];
    let total=0,known=0;
    ids.forEach(id=>{
      const value=document.getElementById(id).value;
      if(value!==''){total+=Number(value);known++;}
    });
    const one=document.getElementById('one-time').value;
    document.getElementById('estimate-total').textContent=known?`₹ ${total.toLocaleString('en-IN')}`:'₹ —';
    document.getElementById('estimate-yearly').textContent=known?`Yearly estimate: ₹ ${(total*12).toLocaleString('en-IN')}${one?` · plus one-time ₹ ${Number(one).toLocaleString('en-IN')}`:''}`:'Yearly estimate: —';
    document.getElementById('estimate-missing').textContent=`${ids.length-known} of ${ids.length} monthly items are not included because no amount was entered.${one?' The one-time amount is separate.':''}`;
  });

  const type=document.getElementById('compare-kind');
  const options=document.getElementById('compare-items');
  const compareChoices=options?Array.from(options.querySelectorAll('input[data-kind]')):[];
  const selectionNote=document.getElementById('compare-selection-note');
  const selectionCount=()=>compareChoices.filter(input=>input.checked).length;
  const updateSelectionNote=()=>{
    if(!selectionNote||!type)return;
    const count=selectionCount();
    const label=type.value==='colleges'?'colleges':'hostels / PGs';
    selectionNote.textContent=count===0?`Choose at least two ${label}.`:`${count} selected. Choose ${count<2?'at least one more':`up to ${3-count} more`} ${label}.`;
  };
  const refresh=()=>{
    if(!type||!options)return;
    compareChoices.forEach(input=>{
      const row=input.closest('.compare-option');
      if(row)row.hidden=input.dataset.kind!==type.value;
      input.checked=false;
    });
    updateSelectionNote();
  };
  type?.addEventListener('change',refresh);
  refresh();
  compareChoices.forEach(input=>input.addEventListener('change',()=>{
    if(selectionCount()>3)input.checked=false;
    updateSelectionNote();
  }));

  const compareButton=document.getElementById('compare-button');
  compareButton?.addEventListener('click',async()=>{
    const selected=compareChoices.filter(input=>input.checked);
    const result=document.getElementById('compare-result');
    result.replaceChildren();
    if(selected.length<2||selected.length>3){
      const note=document.createElement('p');
      note.textContent='Please select two or three options to compare.';
      result.appendChild(note);
      return;
    }
    const kind=type.value==='colleges'?'college':'hostel';
    const ids=selected.map(input=>input.value).join(',');
    try{
      const response=await fetch(`/api/compare?kind=${kind}&ids=${encodeURIComponent(ids)}`);
      if(!response.ok)throw new Error('The selected listings could not be loaded.');
      const data=await response.json();
      const items=data.items;
      const features=Object.keys(items[0]).filter(key=>key!=='name'&&key!=='details_url');
      const wrapper=document.createElement('div');wrapper.className='compare-table-scroll';
      const table=document.createElement('table');table.className='compare-table';
      const head=document.createElement('thead'),headRow=document.createElement('tr');
      const blank=document.createElement('th');blank.scope='col';blank.textContent='Compare';headRow.appendChild(blank);
      items.forEach(item=>{
        const cell=document.createElement('th');cell.scope='col';
        const link=document.createElement('a');link.href=item.details_url;link.textContent=item.name;
        cell.appendChild(link);headRow.appendChild(cell);
      });
      head.appendChild(headRow);table.appendChild(head);
      const body=document.createElement('tbody');
      features.forEach(feature=>{
        const row=document.createElement('tr');
        const heading=document.createElement('th');heading.scope='row';heading.textContent=feature;row.appendChild(heading);
        items.forEach(item=>{
          const cell=document.createElement('td');
          const value=item[feature];cell.textContent=Array.isArray(value)?value.join(', '):String(value);
          row.appendChild(cell);
        });
        body.appendChild(row);
      });
      table.appendChild(body);wrapper.appendChild(table);result.appendChild(wrapper);
    }catch(error){
      const note=document.createElement('p');note.textContent=error.message||'Could not load comparison details.';result.appendChild(note);
    }
  });

  if('serviceWorker'in navigator&&location.protocol.startsWith('http'))
    navigator.serviceWorker.register('/service-worker.js').catch(()=>{});
})();
