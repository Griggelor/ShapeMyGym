/* Ausschließlich im temporären Server von run.py ausführbar. */
(async () => {
  "use strict";
  if (location.protocol !== "http:" || location.hostname !== "127.0.0.1" ||
      window.fitTestRunning || !window.ui || window.ui.token()) return;
  window.fitTestRunning = true;
  const {call, auth, close} = window.ui;
  const test = await call("browser.ready");
  if ((await call("info")).partnerMode!=="local"||!test.isolated || (await call("info")).mode !== "demo") return;

  const $ = selector => document.querySelector(selector);
  const completed = [];
  let active = "Start", error = "", unexpected = "";
  window.addEventListener("error", e => { unexpected = e.message; });
  window.addEventListener("unhandledrejection", e => { unexpected = String(e.reason); });

  function expect(condition, message) {
    if (!condition) throw new Error(message);
  }
  async function waitFor(selector, content = "", previous = null) {
    const until = performance.now() + 6000;
    do {
      expect(!unexpected, unexpected);
      const toast = $("#toast.error:not([hidden])");
      if (toast) throw new Error(toast.innerText);
      const el = $(selector);
      if (el && el !== previous && !el.disabled && (!content || el.innerText.includes(content))) return el;
      await new Promise(resolve => setTimeout(resolve, 25));
    } while (performance.now() < until);
    throw new Error("Nicht gefunden: " + selector + " " + content);
  }
  const click = async selector => (await waitFor(selector)).click();
  async function signOut() {
    if (window.ui.token()) {
      close();
      await call("logout");
      auth("", "Nord");
      await window.fitLogin();
    }
  }
  async function enter(user) {
    // Der Test bleibt bei Rollenwechseln im selben Tab. Die Anmeldung benutzt das echte Formular.
    await signOut();
    const select = await waitFor("#login select");
    select.value = user;
    expect(select.value === user, "Testprofil fehlt: " + user);
    await click("#login button[type=submit]");
    await waitFor(".canvas");
    expect($(".bar-name strong").textContent === user, "Falsches Konto");
  }
  const originalConfirm=window.confirm;
  const choose=async(id,proof)=>{
    const select=await waitFor("#acc-contract");select.value=String(id);select.onchange();
    (await waitFor("#acc-proof")).value=proof;await click("#acc-link");await waitFor("#acc-checkin");
  };
  try{
    await enter("admin");await click("nav [data-go=access]");
    active="Kapri CLOUD mit virtuellem Terminal";
    await click("#acc-kapri-probe");await waitFor("#modal[open]","Bestanden");close();completed.push(active);
    active="Aggregator-Mitglied, Zutritt und Doppelscan";
    await choose(5,"TEST-EP");await click("#acc-checkin");await waitFor("#acc-network","Gültig bis");
    await click("#acc-issue");await click("#acc-active");
    await waitFor("#modal[open]","Erstbesuch bestätigt");await click("#acc-replay");
    await waitFor("#modal[open]","Code bereits verwendet");close();completed.push(active);
    active="Wellpass-Konto und Kartenabgleich";
    await choose(6,"123456789");await click("#acc-wp summary");await click("#acc-lookup");
    await waitFor("#acc-result","Testkarten 0");$("#acc-rfid").value="0x1234";
    window.confirm=()=>true;
    await click("#acc-assign");await waitFor("#acc-result","Testkarten 1");completed.push(active);
    active="Vertragsende in 14 Tagen";
    $("#acc-benefit").value="ending";await click("#acc-apply");await waitFor("#acc-apply");
    await click("#acc-ends");await click("#acc-search");await waitFor("#acc-expiring","Vertrag #6");close();completed.push(active);
    active="Tageskarte über Mollie bezahlen";
    await click("nav [data-go=finance]");
    const bill=(await call("state")).finance.invoices.find(x=>x.contract_id===7);
    await click('[data-fin=invoice][data-key="'+bill.id+'"]');await click("#fin-pay [value=pay]");
    await click("[data-fin=probe-paid]");await waitFor("[data-fin=probe-returned]");completed.push(active);
    active="Teilrückbuchung von 321 Cent";
    await click("[data-fin=probe-returned]");(await waitFor("#fin-correct input")).value="321";
    await click("#fin-correct .primary");await waitFor("[data-fin=probe-reversed]");
    const outstanding=async()=> (await call("state")).finance.invoices.find(x=>x.id===bill.id).open;
    expect(await outstanding()===321,"Teilbetrag abweichend");completed.push(active);
    active="Rückbuchung aufheben";
    await click("[data-fin=probe-reversed]");await click("#fin-correct .primary");
    await waitFor("[data-fin=mandateCheck]","",$("#view [data-fin=mandateCheck]"));
    expect(await outstanding()===0,"Rückbuchung nicht ausgeglichen");completed.push(active);
    active="SEPA-Mandat, gesperrt und gültig";
    await click("[data-fin=mandateCheck]");
    const sample=await waitFor("#fin-mandate-check select");sample.value="pending";
    await click("#fin-mandate-check button");await waitFor("#fin-mandate-result","Keine SEPA-Freigabe");
    sample.value="valid";await click("#fin-mandate-check button");
    await waitFor("#fin-mandate-result","für SEPA bestätigt");completed.push(active);
  }catch(e){error=active+" – "+e.message}
  finally{window.confirm=originalConfirm}
  close();
  const result = document.createElement("section");
  result.className = "card stack";
  const title = document.createElement("h1");
  title.textContent = completed.length + "/" + test.count + " Browserprüfungen erfolgreich";
  result.append(title);
  for (const line of [...completed.map(t => "OK · " + t), ...(error ? ["Fehler · " + error] : [])]) {
    const p = document.createElement("p");
    p.textContent = line;
    result.append(p);
  }
  $("#root").innerHTML = "";
  $("#root").append(result);
  await call("browser.result", {passed:completed.length, error});
})();
