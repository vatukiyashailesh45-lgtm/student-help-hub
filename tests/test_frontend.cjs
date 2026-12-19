// Lightweight DOM harness for the calculator, compare selector, menu and theme.
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const listeners = {};
const elements = {};
function element(id, extras = {}) {
  const item = {
    id, value: '', textContent: '', innerHTML: '', hidden: false, dataset: {}, children: [], className:'', href:'', scope:'',
    classList: { values: new Set(), add(v){this.values.add(v)}, remove(v){this.values.delete(v)}, contains(v){return this.values.has(v)}, toggle(v){if(this.values.has(v)){this.values.delete(v);return false}this.values.add(v);return true} },
    attrs: {}, addEventListener(name, fn){listeners[`${id}:${name}`]=fn},
    setAttribute(name,value){this.attrs[name]=value}, appendChild(node){this.children.push(node);return node},
    replaceChildren(...nodes){this.children=nodes}, ...extras
  };
  elements[id]=item; return item;
}
const choiceNames=['MKBU','GEC Bhavnagar','Student Hostel','Mahuva Girls Hostel'];
const choices=choiceNames.map((name,index)=>{
  const kind=index<2?'colleges':'hostels';
  const row={hidden:false};
  return {id:`compare-choice-${index+1}`,value:String(index+1),textContent:name,dataset:{kind},checked:false,row,
    closest(){return row},addEventListener(name,fn){listeners[`${this.id}:${name}`]=fn}};
});
element('theme-toggle'); element('menu-toggle'); element('mobile-nav');
element('tuition',{value:'1200'}); element('rent',{value:'3000'}); element('food',{value:''});
element('transport-cost',{value:'400'}); element('other',{value:'0'}); element('one-time',{value:'10000'});
element('estimate-total'); element('estimate-yearly'); element('estimate-missing'); element('calculate-cost');
element('compare-kind',{value:'colleges'});
element('compare-items',{querySelectorAll:()=>choices});
element('compare-selection-note');
element('compare-button'); element('compare-result');
const store = new Map();
const context = {
  document:{body:element('body'),getElementById:id=>elements[id]||null,createElement:tag=>element(tag)},
  localStorage:{getItem:key=>store.get(key)||null,setItem:(key,value)=>store.set(key,value)},
  navigator:{serviceWorker:{register:()=>Promise.resolve()}}, location:{protocol:'http:'},
  fetch:async url=>({ok:true,json:async()=>({items:[{name:'MKBU',details_url:'/colleges/1','Area':'Gaurishanker Lake Road','Courses':['B.Sc','M.A.']},{name:'GEC Bhavnagar',details_url:'/colleges/2','Area':'Vidyanagar','Courses':['B.E. Civil']}]})}),
  console, Set
};
vm.runInNewContext(fs.readFileSync('static/app.js','utf8'),context);

async function run(){
listeners['theme-toggle:click']();
assert(elements.body.classList.contains('dark'));
assert.equal(store.get('shh-theme'),'dark');
listeners['menu-toggle:click']();
assert.equal(elements['menu-toggle'].attrs['aria-expanded'],'true');

listeners['calculate-cost:click']();
assert.equal(elements['estimate-total'].textContent,'₹ 4,600');
assert.equal(elements['estimate-yearly'].textContent,'Yearly estimate: ₹ 55,200 · plus one-time ₹ 10,000');
assert.match(elements['estimate-missing'].textContent,/1 of 5 monthly items are not included/);

assert.equal(choices[0].row.hidden,false); assert.equal(choices[2].row.hidden,true);
choices[0].checked=true;choices[1].checked=true;
await listeners['compare-button:click']();
assert.equal(elements['compare-result'].children.length,1);
assert.equal(elements['compare-result'].children[0].className,'compare-table-scroll');
assert.equal(elements['compare-result'].children[0].children[0].className,'compare-table');
elements['compare-kind'].value='hostels';listeners['compare-kind:change']();
choices[2].checked=true;choices[3].checked=true;
await listeners['compare-button:click']();
assert.equal(elements['compare-result'].children[0].children[0].children[1].children.length,2);
console.log('Front-end interaction checks passed (theme, menu, calculator, college/hostel comparisons).');
}
run().catch(error=>{console.error(error);process.exitCode=1});
