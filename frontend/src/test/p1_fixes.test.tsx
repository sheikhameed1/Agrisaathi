import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MarketPage } from "../pages/MarketPage";
import { WeatherPage } from "../pages/WeatherPage";
import { HomeChatPage } from "../pages/HomeChatPage";
import { api } from "../api/endpoints";
import type { Plot } from "../types/api";

const mockPlots: Plot[] = [
  {
    id: "plot-1",
    farmer_id: "farmer-1",
    name: "Wheat Plot",
    district: "Kanpur Dehat",
    lat: 26.38,
    lon: 79.95,
    crop: "wheat",
    area_ha: 0.5,
    local_area_unit: "bigha",
    local_area_value: 2,
    quantity_q: 40,
    is_harvested: true,
    is_selected: true,
  },
  {
    id: "plot-2",
    farmer_id: "farmer-1",
    name: "Potato Plot",
    district: "Kanpur Dehat",
    lat: 26.38,
    lon: 79.95,
    crop: "potato",
    area_ha: 0.5,
    local_area_unit: "bigha",
    local_area_value: 2,
    quantity_q: 60,
    is_harvested: true,
    is_selected: false,
  },
];

let currentSelectedPlot: Plot = mockPlots[0];
const speechMocks = vi.hoisted(() => ({ toggleListening: vi.fn() }));

vi.mock("../context/AppContext", () => ({
  useApp: () => ({
    farmer: {
      id: "farmer-1",
      name: "Ramesh",
      phone: "9999900001",
      language: "en",
      speech_speed: 1,
      text_scale: 1,
      is_demo: false,
    },
    language: "en",
    speechSpeed: 1,
    plots: mockPlots,
    selectedPlot: currentSelectedPlot,
    refreshPlots: vi.fn(),
    selectPlot: vi.fn(),
    logout: vi.fn(),
  }),
}));

vi.mock("../hooks/useSpeech", () => ({
  useSpeech: () => ({
    listening: false,
    speaking: false,
    heardText: "",
    error: null,
    speak: vi.fn(),
    stopSpeaking: vi.fn(),
    toggleListening: speechMocks.toggleListening,
  }),
}));

describe("P1 fixes", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    speechMocks.toggleListening.mockReset();
    currentSelectedPlot = mockPlots[0];
  });

  it("P1.1 MarketPage filters mandi prices by crop and does not auto-set procurement_open", async () => {
    vi.spyOn(api, "getPrices").mockResolvedValue([
      {
        id: 1,
        state: "UP",
        district: "Kanpur Dehat",
        market_name: "Jhinjhak Potato Mandi",
        commodity: "Potato",
        variety: "Local",
        min_price: 800,
        modal_price: 890,
        max_price: 950,
        price_date: "2027-01-01",
        source: "AGMARKNET",
        is_demo: true,
        is_stale: false,
        fetched_at: "2027-01-01T00:00:00Z",
      },
      {
        id: 2,
        state: "UP",
        district: "Kanpur Dehat",
        market_name: "Akbarpur Wheat Mandi",
        commodity: "Wheat",
        variety: "Dara",
        min_price: 2200,
        modal_price: 2350,
        max_price: 2450,
        price_date: "2027-01-01",
        source: "AGMARKNET",
        is_demo: true,
        is_stale: false,
        fetched_at: "2027-01-01T00:00:00Z",
      },
    ]);
    const calcSpy = vi.spyOn(api, "runCalculator").mockResolvedValue({
      crop: "wheat",
      quantity_q: "40.00",
      sell_now_gross: "94000.00",
      sell_now_commission: "0.00",
      sell_now_loading_weighing: "1000.00",
      sell_now_transport: "1200.00",
      sell_now_net: "91800.00",
      sell_now_net_per_q: "2295.00",
      store_label: "home_storage",
      subsidy_applied: "0.00",
      scenarios: [],
      suggested_action: "need_price_range",
      reason_lines: ["Enter later prices"],
      labels: {},
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <MarketPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Akbarpur Wheat Mandi - ₹2350/)).toBeInTheDocument();
    });
    // Potato mandi must NOT be in the wheat calculator dropdown
    expect(screen.queryByRole("option", { name: /Jhinjhak Potato Mandi/ })).not.toBeInTheDocument();

    // Enter MSP without checking procurement_open -> procurement_open must remain false
    const mspInput = screen.getByText(/MSP \(Rs\/q, optional\)/).parentElement!.querySelector("input")!;
    fireEvent.change(mspInput, { target: { value: "2425" } });
    fireEvent.click(screen.getByRole("button", { name: /Calculate take-home/i }));

    await waitFor(() => expect(calcSpy).toHaveBeenCalled());
    expect(calcSpy.mock.calls[0][0].price_now_q).toBe(2350);
    expect(calcSpy.mock.calls[0][0].procurement_open).toBe(false);
  });

  it("P1.3 WeatherPage refresh calls getWeather(plotId, true) once per click and handles plot switch", async () => {
    const wxSpy = vi.spyOn(api, "getWeather").mockResolvedValue({
      snapshot: {
        district: "Kanpur Dehat",
        rain_24h_mm: 0,
        rain_prob_24h: 10,
        rain_prob_6h: 5,
        wind_max_6h_kmh: 8,
        source: "Open-Meteo",
        is_demo: false,
        fetched_at: "2027-01-01T06:00:00Z",
      },
      rules: {
        weather_available: true,
        is_stale: false,
        irrigation_action: "ok_to_irrigate",
        irrigation_reason_hi: "ok",
        irrigation_reason_en: "Irrigation OK",
        spray_action: "ok_to_spray",
        spray_reason_hi: "ok",
        spray_reason_en: "Spray OK",
      },
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { rerender } = render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <WeatherPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    await waitFor(() => expect(wxSpy).toHaveBeenCalledWith("plot-1", false));

    fireEvent.click(screen.getByRole("button", { name: /Refresh/i }));
    await waitFor(() => expect(wxSpy).toHaveBeenCalledWith("plot-1", true));

    fireEvent.click(screen.getByRole("button", { name: /Refresh/i }));
    await waitFor(() => expect(wxSpy).toHaveBeenCalledTimes(3));

    currentSelectedPlot = mockPlots[1];
    rerender(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <WeatherPage />
        </MemoryRouter>
      </QueryClientProvider>
    );
    await waitFor(() => expect(wxSpy).toHaveBeenCalledWith("plot-2", false));
  });

  it("P1.4 HomeChatPage handles streamChat failure without infinite timer loop", async () => {
    vi.spyOn(api, "getFollowUps").mockResolvedValue([]);
    vi.spyOn(api, "getChatHistory").mockResolvedValue([]);
    vi.spyOn(api, "streamChat").mockRejectedValue(new Error("Network dropped"));

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <HomeChatPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: "What is wheat price?" } });
    await act(async () => {
      fireEvent.submit(input.closest("form")!);
    });

    await waitFor(() => {
      expect(screen.getByText(/Network dropped/)).toBeInTheDocument();
    });
  });

  it("keeps dictated text in the composer until the user presses Send", async () => {
    vi.spyOn(api, "getFollowUps").mockResolvedValue([]);
    vi.spyOn(api, "getChatHistory").mockResolvedValue([]);
    const streamSpy = vi.spyOn(api, "streamChat").mockResolvedValue();
    speechMocks.toggleListening.mockImplementation(
      (onTranscript: (transcript: string) => void) => onTranscript("What is wheat price?")
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <HomeChatPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: /Tap the mic to speak/i }));
    expect(screen.getByRole("textbox")).toHaveValue("What is wheat price?");
    expect(streamSpy).not.toHaveBeenCalled();
    expect(screen.getByText("Send")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(streamSpy).toHaveBeenCalledTimes(1));
    expect(streamSpy.mock.calls[0][0].message).toBe("What is wheat price?");
  });

  it("removes the interrupted user message from the visible conversation", async () => {
    vi.spyOn(api, "getFollowUps").mockResolvedValue([]);
    vi.spyOn(api, "getChatHistory").mockResolvedValue([]);
    vi.spyOn(api, "streamChat").mockImplementation(
      ({ signal }) =>
        new Promise<void>((_resolve, reject) => {
          signal?.addEventListener(
            "abort",
            () => reject(new DOMException("Aborted", "AbortError")),
            { once: true }
          );
        })
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <HomeChatPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: "What is wheat price?" } });
    fireEvent.submit(input.closest("form")!);
    const chat = screen.getByRole("region", { name: "Chat messages" });
    expect(within(chat).getByText("What is wheat price?")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Stop response" }));
    await waitFor(() =>
      expect(within(chat).queryByText("What is wheat price?")).not.toBeInTheDocument()
    );
    expect(screen.getByRole("textbox")).toHaveValue("What is wheat price?");
  });
});
