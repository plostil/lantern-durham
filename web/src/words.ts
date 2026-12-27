import type { Release } from "./data";

const MONTHS = "January February March April May June July August September October November December".split(" ");
export const month = (m: string) => `${MONTHS[+m.slice(5) - 1]} ${m.slice(0, 4)}`;
export const shortMonth = (m: string) => `${MONTHS[+m.slice(5) - 1].slice(0, 3)} ${m.slice(0, 4)}`;
export const number = (v: number) => (v === 0 ? "0" : v < 0.05 ? "under 0.1" : v.toFixed(1));
export const percent = (v: number) => `${(v * 100).toFixed(1)}%`;
export const plural = (n: number, one: string) => `${n.toLocaleString("en-GB")} ${one}${n === 1 ? "" : "s"}`;
export const lower = (type: string) => type.charAt(0).toLowerCase() + type.slice(1);
export const place = (r: Release, c: number) => `Near ${r.squares[c].near}, square ${r.squares[c].ref}`;
export const LEVELS = ["Lower count", "Be aware", "Extra care"];
export const MODEL_LEVELS = ["Lower forecast", "Next 10%", "Highest 5%"];

/** True once the forecast month has ended, by the visitor's own calendar. */
export function ended(forecastMonth: string, now = new Date()) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}` > forecastMonth;
}

export const TIPS: Record<string, string> = {
  "Violence and sexual offences": "Go with other people late at night and keep to busy, lit streets.",
  "Anti-social behaviour": "Choose a busier route in the evening and report repeat problems on 101.",
  Shoplifting: "Mostly affects shops. Little change needed for visitors.",
  "Criminal damage and arson": "Park in lit, overlooked spots.",
  Burglary: "Lock doors and windows, including in student houses.",
  "Vehicle crime": "Leave nothing on show and check the car is locked.",
  "Bicycle theft": "Lock the frame and wheel to a fixed stand with a strong lock.",
  "Theft from the person": "Keep phones and wallets zipped away in crowds.",
  "Other theft": "Keep bags with you in cafes and libraries.",
  "Public order": "Move away from trouble and call 999 if anyone is in danger.",
  Robbery: "Keep to busy streets and hand over property if threatened.",
};
