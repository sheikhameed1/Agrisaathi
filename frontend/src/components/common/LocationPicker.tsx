import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { MapPin, Search } from "lucide-react";
import { api } from "../../api/endpoints";
import type { Language, LocationSuggestion } from "../../types/api";
import { getCurrentLocation } from "../../utils/geolocation";

export interface SelectedLocation {
  district: string;
  state: string;
  location_label: string;
  lat: number;
  lon: number;
  location_accuracy: "approximate" | "gps";
}

interface Props {
  language: Language;
  value: SelectedLocation;
  onChange: (next: SelectedLocation) => void;
}

export const LocationPicker: React.FC<Props> = ({ language, value, onChange }) => {
  const [searchText, setSearchText] = useState("");
  const [suggestions, setSuggestions] = useState<LocationSuggestion[]>([]);
  const [searching, setSearching] = useState(false);
  const [gpsBusy, setGpsBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const districtsQuery = useQuery({
    queryKey: ["upDistricts"],
    queryFn: () => api.listUpDistricts(),
    staleTime: 1000 * 60 * 60,
  });

  useEffect(() => {
    const trimmed = searchText.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      return;
    }
    const timer = window.setTimeout(async () => {
      setSearching(true);
      try {
        const res = await api.searchLocations(trimmed);
        setSuggestions(res);
      } catch {
        setSuggestions([]);
      } finally {
        setSearching(false);
      }
    }, 350);
    return () => window.clearTimeout(timer);
  }, [searchText]);

  const handleUseGps = async () => {
    setGpsBusy(true);
    setErrMsg(null);
    setStatusMsg(null);
    try {
      const coords = await getCurrentLocation();
      let district = value.district || "Kanpur Dehat";
      let state = "Uttar Pradesh";
      let label = `${coords.lat.toFixed(4)}, ${coords.lon.toFixed(4)}`;
      try {
        const resolved = await api.reverseLocation(coords.lat, coords.lon);
        if (resolved.district) district = resolved.district;
        if (resolved.state) state = resolved.state;
        if (resolved.location_label) label = resolved.location_label;
      } catch {
        // Keep coordinates even if reverse-geocoding is temporarily unavailable
      }
      onChange({
        district,
        state,
        location_label: label,
        lat: coords.lat,
        lon: coords.lon,
        location_accuracy: "gps",
      });
      setSearchText("");
      setSuggestions([]);
      setStatusMsg(
        language === "hi"
          ? `GPS स्थान सहेजा गया: ${district}`
          : `GPS saved: ${district}`
      );
    } catch {
      setErrMsg(
        language === "hi"
          ? "GPS स्थान नहीं मिला। अनुमति दें या नीचे जिला/शहर चुनें।"
          : "Could not get GPS location. Allow access or select your district/town below."
      );
    } finally {
      setGpsBusy(false);
    }
  };

  const handleDistrictSelect = (districtName: string) => {
    const found = districtsQuery.data?.find((d) => d.name === districtName);
    if (!found) return;
    setErrMsg(null);
    setStatusMsg(null);
    onChange({
      district: found.name,
      state: "Uttar Pradesh",
      location_label: `${found.name}, Uttar Pradesh`,
      lat: found.lat,
      lon: found.lon,
      location_accuracy: "approximate",
    });
  };

  const handleSuggestionPick = (item: LocationSuggestion) => {
    setErrMsg(null);
    setStatusMsg(null);
    setSearchText("");
    setSuggestions([]);
    onChange({
      district: item.district,
      state: item.state || "Uttar Pradesh",
      location_label: item.label,
      lat: item.lat,
      lon: item.lon,
      location_accuracy: "approximate",
    });
  };

  return (
    <div className="space-y-2.5 rounded-2xl border border-leaf-600/20 bg-leaf-50/40 p-3">
      <button
        type="button"
        onClick={() => void handleUseGps()}
        disabled={gpsBusy}
        className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-white px-3 py-2 text-sm font-semibold text-leaf-800 shadow-sm disabled:opacity-60"
      >
        <MapPin className="h-4 w-4" />
        {gpsBusy
          ? language === "hi"
            ? "GPS और जिला खोजा जा रहा है..."
            : "Detecting GPS & district..."
          : language === "hi"
            ? "फ़ोन GPS से स्थान और जिला भरें"
            : "Auto-fill location & district from GPS"}
      </button>

      <div className="grid gap-2 sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs font-medium text-soil-700">
            {language === "hi" ? "जिला चुनें (उत्तर प्रदेश)" : "Select District (UP)"}
          </label>
          <select
            value={value.district}
            onChange={(e) => handleDistrictSelect(e.target.value)}
            className="min-h-10 w-full rounded-xl border border-soil-200 bg-white px-3 py-2 text-sm"
          >
            {districtsQuery.data?.map((d) => (
              <option key={d.name} value={d.name}>
                {d.name}
              </option>
            )) ?? <option value={value.district}>{value.district}</option>}
          </select>
        </div>

        <div className="relative">
          <label className="mb-1 block text-xs font-medium text-soil-700">
            {language === "hi" ? "गाँव / कस्बा / शहर खोजें" : "Search village, town, or city"}
          </label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-soil-700/50" />
            <input
              type="text"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder={language === "hi" ? "जैसे: बरेली, लखनऊ, पुखरायां..." : "e.g., Bareilly, Lucknow..."}
              className="min-h-10 w-full rounded-xl border border-soil-200 bg-white py-2 pl-9 pr-3 text-sm"
            />
          </div>
          {searching && (
            <p className="mt-1 text-[11px] text-soil-700/70">
              {language === "hi" ? "खोजा जा रहा है..." : "Searching..."}
            </p>
          )}
          {suggestions.length > 0 && (
            <ul className="mt-1 max-h-40 overflow-y-auto rounded-xl border border-soil-200 bg-white shadow-card">
              {suggestions.map((item, idx) => (
                <li key={`${item.label}-${idx}`}>
                  <button
                    type="button"
                    onClick={() => handleSuggestionPick(item)}
                    className="w-full border-b border-soil-100 px-3 py-2 text-left text-xs hover:bg-leaf-50"
                  >
                    <span className="font-semibold text-soil-900">{item.district}</span>
                    <span className="block truncate text-[11px] text-soil-700/80">{item.label}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <p className="text-xs text-soil-800/80">
        {value.location_accuracy === "gps"
          ? language === "hi"
            ? "सटीक फ़ोन GPS"
            : "Phone GPS"
          : language === "hi"
            ? "चुना गया स्थान (अनुमानित)"
            : "Selected location (approximate)"}
        {": "}
        <span className="font-semibold">{value.location_label || value.district}</span>
      </p>
      {statusMsg && <p className="text-xs font-medium text-leaf-700">{statusMsg}</p>}
      {errMsg && <p className="text-xs font-medium text-red-700">{errMsg}</p>}
    </div>
  );
};
