// Exercise contact selection and tel: link generation without placing calls.
const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
const nodes={};
const page={
  document:{getElementById(id){return nodes[id]??={setCustomValidity(){},replaceChildren(){},add(){}}},querySelector(){return {}}},
  window:{isSecureContext:true},navigator:{contacts:{}},Option:class{}
};
vm.runInNewContext(fs.readFileSync('desk.js','utf8').replace(/refresh\(\)\s*$/,''),page);
assert.equal(page.normalized('09876543210'),'+919876543210');
assert.equal(page.normalized('+91 98765-43210'),'+919876543210');
assert.equal(page.dial('*123#'),'');
assert.equal(page.dial('+12025550123;12'),'');
assert.match(page.dial('+1 (202) 555-0123'),/href="tel:\+12025550123"/);
page.navigator.userAgent='Android';
assert.ok(page.dial('+12025550123').includes('intent://number/+12025550123#Intent;scheme=hanifacaller;package=in.hanifa.feedesk;end'));
assert.equal(page.dial('+12025550123#Intent;end'),'');
(async()=>{
  page.navigator.contacts.select=async fields=>{
    assert.equal(fields.join(','),'tel');
    return [{tel:['+12025550123']}]
  };
  await page.pickNumber();
  assert.equal(nodes.phone.value,'+12025550123');
  assert.match(nodes.dialNow.innerHTML,/href="tel:\+12025550123"/);
  page.navigator.contacts.select=async()=>[{tel:['+12025550123','+12025550124']}];
  await page.pickNumber();
  assert.equal(nodes.numbers.hidden,false);
  assert.equal(nodes.dialNow.innerHTML,'');
  console.log('Dial checks passed')
})().catch(e=>{console.error(e);process.exitCode=1});
