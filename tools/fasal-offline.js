(() => {
  "use strict";
  // The download keeps its three screens in one portable file.
  function showScreen() {
    const hash = location.hash;
    const screen = hash === "#practice" ? "practice" :
      ["#planner", "#shipment", "#results"].includes(hash) ? "planner" : "home";
    for (const id of ["home", "planner", "practice"]) {
      const section = document.getElementById(id);
      if (section) section.hidden = id !== screen;
    }
    const target = document.getElementById(hash.slice(1));
    if (target) target.scrollIntoView();
  }
  if (document.getElementById("home")) {
    window.addEventListener("hashchange", showScreen);
    showScreen();
  }
  const trips = JSON.parse(document.getElementById("demo-trips").textContent);
  const cases = JSON.parse(document.getElementById("demo-cases").textContent);
  const form = document.querySelector("#shipment-form");
  const quick = document.getElementById("home-shipment");
  if (quick) {
    quick.addEventListener("submit", event => {
      event.preventDefault();
      for (const name of ["pickup", "dropoff", "weight_kg"]) {
        form.elements[name].value = quick.elements[name].value;
        form.elements[name].dispatchEvent(new Event("change"));
        form.elements[name].dispatchEvent(new Event("input"));
      }
      location.hash = "planner";
      showScreen();
      form.requestSubmit();
    });
  }
  const results = document.getElementById("results");
  const summary = document.getElementById("offline-summary");
  const currency = new Intl.NumberFormat("en-PK", {maximumFractionDigits: 0});
  const kilos = new Intl.NumberFormat("en-PK", {maximumFractionDigits: 1});
  const number = (value) => currency.format(value / 10000);
  const scaled = (value) => Math.round(Number(value) * 100);
  const wholePkr = (value) => Math.round(value / 10000) * 10000;
  const attr = (value) => String(value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);

  // Same demo checks as the Django version. Prices and weights are scaled
  // integers so a comparison is exact even when the form uses decimals.
  function evaluate(data, trip) {
    const pickup = trip.stops.findIndex((stop) => stop.name === data.pickup);
    const dropoff = trip.stops.findIndex((stop) => stop.name === data.dropoff);
    let rejection = "";
    if (pickup === -1) rejection = "Pickup is not on this trip.";
    else if (dropoff === -1) rejection = "Drop-off is not on this trip.";
    else if (pickup > dropoff) rejection = "This trip reaches the drop-off before the pickup.";
    else if (data.weight > trip.spare_kg * 100) rejection = "Not enough spare weight capacity.";
    else if (trip.stops[dropoff].arrival > data.deadline) rejection = "Reaches the destination after your deadline.";
    if (rejection) return {trip, rejection};
    const freight = wholePkr(data.weight * trip.rate_per_kg * 100);
    const mandi = wholePkr(data.saleable * data.mandiPrice) - freight - data.handling * 100;
    const saving = data.hire !== null && data.weight <= 50000 ? data.hire * 100 - freight : null;
    return {trip, arrival: trip.stops[dropoff].arrival, mandi, difference: mandi - data.farmNet, freight, saving};
  }

  function tripCard({trip, arrival, mandi, difference, freight, saving}, data) {
    const comparison = saving === null ? "" : saving > 0
      ? `<br>PKR ${number(saving)} less than whole hire`
      : saving === 0 ? "<br>Same cost as whole hire" : "<br>Sharing costs more than hiring the whole vehicle";
    return `<article class="trip">
      <div class="trip-head"><h3>${trip.name}</h3><span class="fit">Route fits</span></div>
      <p>Arrives ${arrival} · ${trip.spare_kg} kg spare</p>
      <p><strong>PKR ${number(freight)} shared transport cost</strong> · PKR ${trip.rate_per_kg}/kg${comparison}</p>
      <div class="trip-estimate">
        <div><small>Estimated amount you keep</small><strong>PKR ${number(mandi)}</strong></div>
        <span class="delta ${difference < 0 ? "lower" : ""}">${difference > 0 ? "+" : ""}${number(difference)} vs farm gate</span>
      </div>
      <label class="plan-choice"><input type="radio" name="plan-choice" aria-label="Select ${attr(trip.name)}"> Select plan</label>
      <button class="contact-button" type="button" data-contact data-pickup="${attr(data.pickup)}" data-dropoff="${attr(data.dropoff)}" data-weight="${data.weight / 100}" data-arrival="${attr(data.deadline)}">Prepare carrier message</button></article>`;
  }

  function showResults(data) {
    const checked = trips.map((trip) => evaluate(data, trip));
    const matches = checked.filter((row) => !row.rejection).sort((a, b) => b.mandi - a.mandi);
    const rejected = checked.filter((row) => row.rejection);
    const count = (total) => `${total} trip${total === 1 ? "" : "s"}`;
    // Only the fixed, bundled demo dataset and formatted numbers enter this HTML.
    summary.innerHTML = `
      <p class="sale-weight">${kilos.format(data.saleable / 100)} kg expected to sell · ${kilos.format(data.unsold / 100)} kg unsold</p>
      <p class="results-count">${count(matches.length)} fit · shared trips ranked by estimated proceeds</p>
      <div class="trips plan-grid"><article class="trip"><h3>Farm-gate sale</h3><p>Buyer collects the whole load</p>
      <div class="trip-estimate"><div><small>Estimated amount you keep</small><strong>PKR ${number(data.farmNet)}</strong></div></div><label class="plan-choice"><input type="radio" name="plan-choice" aria-label="Select farm-gate sale"> Select plan</label></article>
      ${data.hire === null ? "" : `<article class="trip"><h3>Whole 500 kg pickup</h3><p>Hire cost · PKR ${number(data.hire * 100)}</p>
      ${data.weight <= 50000 ? `<p>${kilos.format(500 - data.weight / 100)} kg of capacity would be unused.</p>
      <div class="trip-estimate"><div><small>Estimated amount you keep</small><strong>PKR ${number(wholePkr(data.saleable * data.mandiPrice) - (data.handling + data.hire) * 100)}</strong></div></div><label class="plan-choice"><input type="radio" name="plan-choice" aria-label="Select whole pickup"> Select plan</label>` : "A 500 kg pickup cannot carry this load in one trip."}</article>`}
      ${matches.map((row) => tripCard(row, data)).join("")}</div>
      ${matches.length ? "" : '<p class="empty">No demo trips fit this shipment. Check the route, try a smaller load, or adjust the deadline.</p>'}
      ${rejected.length ? `<details class="rejected"><summary>${count(rejected.length)} excluded · see why</summary><ul>
      ${rejected.map(({trip, rejection}) => `<li><strong>${trip.name}</strong><span>${rejection}</span></li>`).join("")}
      </ul></details>` : ""}
      <p class="calculation-note">Estimate = value of sold produce − transport cost − fees. Amounts calculated from kilos are rounded to the nearest PKR. Transport cost is based on the whole load. The warehouse case assumes a later sale; include storage fees if applicable. Production costs and buyer availability are outside this estimate.</p>`;
  }

  const dropoffInput = form.elements.dropoff;
  const clearError = () => dropoffInput.setCustomValidity("");
  form.elements.pickup.addEventListener("change", clearError);
  dropoffInput.addEventListener("change", clearError);
  const unsoldInput = form.elements.unsold_kg;
  const clearWeightError = () => unsoldInput.setCustomValidity("");
  unsoldInput.addEventListener("input", clearWeightError);
  form.elements.weight_kg.addEventListener("input", clearWeightError);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const fields = new FormData(form);
    if (fields.get("pickup") === fields.get("dropoff")) {
      dropoffInput.setCustomValidity("Choose a destination different from the pickup point.");
      dropoffInput.reportValidity();
      return;
    }
    const weight = scaled(fields.get("weight_kg"));
    const unsold = scaled(fields.get("unsold_kg") || 0);
    if (unsold > weight) {
      unsoldInput.setCustomValidity("Unsold weight cannot exceed the load weight.");
      unsoldInput.reportValidity();
      return;
    }
    showResults({
      pickup: fields.get("pickup"),
      dropoff: fields.get("dropoff"),
      deadline: fields.get("latest_arrival"),
      weight,
      unsold,
      saleable: weight - unsold,
      hire: fields.get("hire_quote") ? scaled(fields.get("hire_quote")) : null,
      farmNet: wholePkr(weight * scaled(fields.get("farm_price"))),
      mandiPrice: scaled(fields.get("mandi_price")),
      handling: scaled(fields.get("handling_fees")),
    });
    results.focus();
    results.scrollIntoView({block: "nearest"});
  });
  document.querySelectorAll("[data-example]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      clearError();
      clearWeightError();
      location.hash = "planner";
      showScreen();
      Object.entries(cases[link.dataset.example]).forEach(([name, value]) => {
        form.elements[name].value = value;
      });
      form.requestSubmit();
    });
  });
  document.getElementById("offline-reset").addEventListener("click", (event) => {
    event.preventDefault();
    location.reload();
  });
})();
