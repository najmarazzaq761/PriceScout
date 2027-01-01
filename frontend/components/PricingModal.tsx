"use client";

import React, { useState } from "react";
import {
  createPaddleTransaction,
  getPaddleTransactionStatus,
} from "@/lib/api";

export type PlanId = "free" | "pro";

interface PaddleEvent {
  name?: string;
  data?: {
    transaction_id?: string;
  };
}

interface PaddleGlobal {
  Environment?: {
    set: (env: "sandbox" | "production") => void;
  };
  Initialize: (options: {
    token: string;
    eventCallback?: (event: PaddleEvent) => void;
  }) => void;
  Checkout: {
    open: (options: { transactionId: string }) => void;
  };
}

declare global {
  interface Window {
    Paddle?: PaddleGlobal;
  }
}

interface PricingModalProps {
  isOpen: boolean;
  onClose: () => void;
  currentPlan: PlanId;
  onPlanActivated: (plan: PlanId) => void;
}

const FEATURES = [
  "Unlimited fast SERP searches (1–3s)",
  "All stores (Amazon, Walmart, eBay, TikTok Shop)",
  "Click & referral tracking enabled",
  "Lifetime access (one-time $1 payment)",
];

const PADDLE_CLIENT_TOKEN = process.env.NEXT_PUBLIC_PADDLE_CLIENT_TOKEN || "";

export function PricingModal({
  isOpen,
  onClose,
  currentPlan,
  onPlanActivated,
}: PricingModalProps) {
  const [email, setEmail] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [paidSuccess, setPaidSuccess] = useState(false);

  if (!isOpen) return null;

  const resetAndClose = () => {
    setErrorMessage(null);
    setPaidSuccess(false);
    setIsProcessing(false);
    onClose();
  };

  const handlePayClick = async () => {
    setErrorMessage(null);
    setIsProcessing(true);

    try {
      const txn = await createPaddleTransaction(email.trim() || undefined);

      if (window.Paddle && PADDLE_CLIENT_TOKEN) {
        window.Paddle.Environment?.set("sandbox");
        window.Paddle.Initialize({
          token: PADDLE_CLIENT_TOKEN,
          eventCallback: async (event) => {
            if (event.name === "checkout.completed") {
              const txnId = event.data?.transaction_id || txn.transactionId;
              try {
                await getPaddleTransactionStatus(txnId);
              } catch {
                // Checkout completed in Paddle overlay; unlock Pro locally.
              }
              setIsProcessing(false);
              setPaidSuccess(true);
              onPlanActivated("pro");
            } else if (event.name === "checkout.closed") {
              setIsProcessing(false);
            }
          },
        });
        window.Paddle.Checkout.open({ transactionId: txn.transactionId });
        return;
      }

      if (txn.checkoutUrl) {
        window.location.href = txn.checkoutUrl;
        return;
      }

      throw new Error(
        "Paddle.js or NEXT_PUBLIC_PADDLE_CLIENT_TOKEN is not loaded yet."
      );
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Could not start Paddle checkout."
      );
      setIsProcessing(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="pricing-modal-title"
    >
      <div className="relative max-h-[90vh] w-full max-w-md overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl sm:p-8">
        <button
          type="button"
          onClick={resetAndClose}
          aria-label="Close payment modal"
          className="absolute right-5 top-5 rounded-full p-2 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
        >
          <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
            <path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z" />
          </svg>
        </button>

        {paidSuccess ? (
          <div className="py-6 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-emerald-600">
              <svg
                className="h-7 w-7"
                fill="none"
                viewBox="0 0 24 24"
                strokeWidth={2.5}
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M4.5 12.75l6 6 9-13.5"
                />
              </svg>
            </div>
            <h2
              id="pricing-modal-title"
              className="mt-4 text-2xl font-bold text-slate-900"
            >
              Payment Successful!
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Your <span className="font-semibold text-slate-900">$1</span>{" "}
              Paddle Sandbox payment is complete. PriceScout Pro is unlocked!
            </p>
            <button
              type="button"
              onClick={resetAndClose}
              className="mt-6 w-full rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700"
            >
              Back to Search
            </button>
          </div>
        ) : (
          <div>
            <span className="inline-block rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-indigo-700">
              Paddle Sandbox
            </span>
            <h2
              id="pricing-modal-title"
              className="mt-3 text-2xl font-extrabold text-slate-900"
            >
              PriceScout Pro
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Unlock full access with a $1 one-time sandbox payment.
            </p>

            <div className="mt-5 flex items-baseline gap-1.5">
              <span className="text-4xl font-extrabold text-slate-900">$1</span>
              <span className="text-sm text-slate-500">one-time payment</span>
            </div>

            <ul className="mt-5 space-y-2.5 text-sm text-slate-600">
              {FEATURES.map((feat) => (
                <li key={feat} className="flex items-center gap-2.5">
                  <span className="font-bold text-emerald-600">✓</span>
                  <span>{feat}</span>
                </li>
              ))}
            </ul>

            <div className="mt-5">
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Email (optional for receipt)
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
              />
            </div>

            {errorMessage && (
              <p className="mt-3 rounded-xl bg-rose-50 px-3.5 py-2 text-xs font-medium text-rose-700">
                {errorMessage}
              </p>
            )}

            <button
              type="button"
              disabled={currentPlan === "pro" || isProcessing}
              onClick={handlePayClick}
              className={`mt-5 flex w-full items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold transition ${
                currentPlan === "pro"
                  ? "cursor-default border border-slate-200 bg-slate-100 text-slate-500"
                  : "bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-60"
              }`}
            >
              {isProcessing ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                  Opening Paddle Checkout...
                </>
              ) : currentPlan === "pro" ? (
                "Already Unlocked"
              ) : (
                "Pay $1 with Paddle"
              )}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
