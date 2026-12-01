/* Wires everything together once the page is ready. */
document.addEventListener("DOMContentLoaded", function () {
  var A = window.Arkusch;

  // 1. Buttons and links depend on config; set them before text is translated.
  if (A.stores) A.stores.init();

  // 2. Free / PRO lists (built before translation so the new elements get their text)
  if (A.plans) A.plans.init();

  // 3. Language content follows the static route's <html lang>.
  A.i18n.init();

  // 4. Clips (need the route language for captions)
  if (A.reels) A.reels.init();
});
