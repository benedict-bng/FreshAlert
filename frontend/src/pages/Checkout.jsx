import { useEffect, useMemo, useState } from "react";
import Navbar from "../components/Navbar.jsx";
import { api } from "../api.js";
import { useApi } from "../hooks.js";
import { ksh } from "../utils.js";

function normalizePhone(phone) {
  const digits = phone.replace(/\D/g, "");
  if (/^07\d{8}$/.test(digits)) return `254${digits.slice(1)}`;
  if (/^01\d{8}$/.test(digits)) return `254${digits.slice(1)}`;
  if (/^254\d{9}$/.test(digits)) return digits;
  return "";
}

export default function Checkout() {
  const batchesRequest = useApi("/batches/");
  const actionsRequest = useApi("/actions/");
  const [batchId, setBatchId] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [phone, setPhone] = useState("");
  const [initiating, setInitiating] = useState(false);
  const [payment, setPayment] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const discounted = useMemo(() => {
    const discountByBatch = {};
    for (const action of actionsRequest.data || []) {
      if (action.action_type === "discounted" && action.batch) {
        discountByBatch[action.batch] = action;
      }
    }

    return (batchesRequest.data || [])
      .filter((batch) => discountByBatch[batch.id])
      .map((batch) => ({
        ...batch,
        discount: discountByBatch[batch.id],
      }));
  }, [batchesRequest.data, actionsRequest.data]);

  const selected = discounted.find((batch) => String(batch.id) === batchId) || null;
  const quantityNumber = Math.max(1, Number(quantity) || 1);
  const payable = selected ? quantityNumber * Number(selected.selling_price) : 0;

  useEffect(() => {
    if (!payment || payment.status !== "PENDING") return undefined;

    const timer = window.setInterval(async () => {
      try {
        const latest = await api.get(`/payments/${payment.id}/`);
        setPayment(latest);
        if (latest.status === "SUCCESSFUL") {
          setMessage("Payment successful. Stock was updated.");
          batchesRequest.reload();
        } else if (latest.status === "FAILED") {
          setError(latest.result_description || "The M-Pesa payment failed or was cancelled.");
        }
      } catch (err) {
        setError(err.message);
      }
    }, 3000);

    return () => window.clearInterval(timer);
  }, [payment, batchesRequest]);

  useEffect(() => {
    if (selected && quantityNumber > selected.quantity_remaining) {
      setQuantity(String(selected.quantity_remaining));
    }
  }, [selected, quantityNumber]);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setMessage("");

    if (!selected) {
      setError("Select a discounted product.");
      return;
    }

    if (!normalizePhone(phone)) {
      setError("Enter a valid Kenyan M-Pesa phone number.");
      return;
    }

    if (!Number.isInteger(quantityNumber) || quantityNumber < 1) {
      setError("Enter a valid quantity.");
      return;
    }

    if (quantityNumber > selected.quantity_remaining) {
      setError(`Only ${selected.quantity_remaining} unit(s) are available.`);
      return;
    }

    setInitiating(true);
    try {
      const result = await api.post("/payments/initiate/", {
        stock_batch_id: selected.id,
        quantity: quantityNumber,
        customer_phone: normalizePhone(phone),
      });
      setPayment(result.payment);
      setMessage(
        `M-Pesa prompt sent to ${phone}. Check your phone and enter your M-Pesa PIN to complete payment.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setInitiating(false);
    }
  };

  const loading = batchesRequest.loading || actionsRequest.loading;
  const loadError = batchesRequest.error || actionsRequest.error;

  return (
    <>
      <Navbar title="Discounted products / checkout" subtitle="Sandbox M-Pesa test checkout">
        <span className="sandbox-badge">SANDBOX TEST MODE</span>
      </Navbar>

      {loadError && <div className="alert alert-error">{loadError}</div>}
      {error && <div className="alert alert-error">{error}</div>}
      {message && <div className="alert alert-success">{message}</div>}

      <section className="card">
        {loading && !discounted.length ? (
          <p className="muted">Loading discounted products...</p>
        ) : discounted.length === 0 ? (
          <p className="empty">No discounted stock is available. Record a discount from Expiry Alerts or Actions &amp; Waste.</p>
        ) : (
          <form className="checkout-layout" onSubmit={submit}>
            <div>
              <label className="field">
                <span>Discounted product</span>
                <select
                  value={batchId}
                  onChange={(event) => {
                    setBatchId(event.target.value);
                    setQuantity("1");
                    setPayment(null);
                    setError("");
                    setMessage("");
                  }}
                  required
                >
                  <option value="">Select a product...</option>
                  {discounted.map((batch) => (
                    <option key={batch.id} value={batch.id}>
                      {batch.product_name} ({batch.batch_number}) - {ksh(batch.selling_price)}
                    </option>
                  ))}
                </select>
              </label>

              {selected && (
                <div className="checkout-product">
                  <div>
                    <strong>{selected.product_name}</strong>
                    <div className="muted small">{selected.category_name} / {selected.batch_number}</div>
                  </div>
                  <div className="checkout-prices">
                    <span className="muted small">Original</span>
                    <del>{ksh(selected.discount.previous_price)}</del>
                    <span className="muted small">Discounted</span>
                    <strong>{ksh(selected.selling_price)}</strong>
                  </div>
                  <div className="checkout-stock">
                    <span className="muted small">Available</span>
                    <strong>{selected.quantity_remaining} units</strong>
                  </div>
                </div>
              )}
            </div>

            <div className="checkout-summary">
              <label className="field">
                <span>Quantity</span>
                <input
                  type="number"
                  min="1"
                  max={selected?.quantity_remaining || 1}
                  step="1"
                  value={quantity}
                  onChange={(event) => setQuantity(event.target.value)}
                  disabled={!selected}
                  required
                />
              </label>

              <label className="field">
                <span>M-Pesa phone number</span>
                <input
                  type="tel"
                  placeholder="0712345678"
                  value={phone}
                  onChange={(event) => setPhone(event.target.value)}
                  disabled={!selected}
                  required
                />
                <small className="muted">Use a Daraja sandbox test number.</small>
              </label>

              <div className="checkout-total">
                <span>Total payable</span>
                <strong>{ksh(payable)}</strong>
              </div>

              {payment && (
                <div className={`payment-status payment-${payment.status.toLowerCase()}`}>
                  {payment.status === "PENDING" && "Waiting for M-Pesa confirmation..."}
                  {payment.status === "SUCCESSFUL" && "Payment successful"}
                  {payment.status === "FAILED" && "Payment failed or cancelled"}
                </div>
              )}

              <button
                className="btn btn-primary checkout-pay"
                disabled={!selected || initiating || payment?.status === "PENDING"}
              >
                {initiating ? "Starting M-Pesa..." : "Pay with M-Pesa"}
              </button>
            </div>
          </form>
        )}
      </section>
    </>
  );
}
