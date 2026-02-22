export const MONTH_NAMES = [
  "",
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

export const COMPONENT_LABELS: Record<string, string> = {
  airport_traffic: "Airport Traffic",
  route_congestion: "Route Congestion",
  weather: "Weather",
  historical_delay: "Historical Delay",
  mechanical: "Mechanical",
};

export const COMPONENT_COLORS: Record<string, string> = {
  airport_traffic: "#4C78A8",
  route_congestion: "#F58518",
  weather: "#E45756",
  historical_delay: "#72B7B2",
  mechanical: "#9D755D",
};

export function riskColor(score: number): string {
  if (score < 30) return "text-emerald-500";
  if (score < 60) return "text-amber-500";
  return "text-red-500";
}

export function riskBgColor(score: number): string {
  if (score < 30) return "bg-emerald-500";
  if (score < 60) return "bg-amber-500";
  return "bg-red-500";
}
