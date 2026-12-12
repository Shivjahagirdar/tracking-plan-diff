// checkout flow
mixpanel.track("checkout_started", { cart_value: 42, currency: "USD", items: { count: 2 } });
posthog.capture("checkout_complete", { cart_value: 42 });
gtag('event', 'add_to_cart', { value: 3 });
const name = pickName();
analytics.track(name, {});
analytics.track(`page_${slug}`);
function track(evt) { return evt; }
