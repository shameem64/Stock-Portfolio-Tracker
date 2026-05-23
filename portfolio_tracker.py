import datetime
import json
import os
import threading
import tkinter as tk
import urllib.request
import urllib.error
from dataclasses import dataclass
from tkinter import ttk
from typing import List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
POSITIONS_FILE = os.path.join(BASE_DIR, "positions.json")

@dataclass
class Position:
    symbol: str
    shares: float
    cost_per_share: float
    current_price: float

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "shares": self.shares,
            "cost_per_share": self.cost_per_share,
            "current_price": self.current_price,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Position":
        return cls(
            symbol=data.get("symbol", "").upper(),
            shares=float(data.get("shares", 0)),
            cost_per_share=float(data.get("cost_per_share", 0)),
            current_price=float(data.get("current_price", 0)),
        )


def format_currency(value: float) -> str:
    return f"${value:,.2f}"


class Portfolio:
    def __init__(self, positions: List[Position]) -> None:
        self.positions = positions

    def total_value(self) -> float:
        return sum(position.current_price * position.shares for position in self.positions)

    def total_cost(self) -> float:
        return sum(position.cost_per_share * position.shares for position in self.positions)

    def profit_loss(self) -> float:
        return self.total_value() - self.total_cost()

    def allocation(self) -> List[dict]:
        total = self.total_value()
        if total == 0:
            return []
        return [
            {
                "symbol": position.symbol,
                "value": position.current_price * position.shares,
                "percent": (position.current_price * position.shares * 100) / total,
            }
            for position in self.positions
        ]

    def save_to_file(self, file_path: str) -> None:
        with open(file_path, "w", encoding="utf-8") as file:
            json.dump([position.to_dict() for position in self.positions], file, indent=2)

    @classmethod
    def load_from_file(cls, file_path: str) -> "Portfolio":
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except (FileNotFoundError, json.JSONDecodeError):
            return cls([])

        positions = []
        for item in data:
            try:
                positions.append(Position.from_dict(item))
            except (TypeError, ValueError):
                continue

        return cls(positions)


class PortfolioUI:
    def __init__(self, root: tk.Tk, portfolio: Portfolio) -> None:
        self.root = root
        self.portfolio = portfolio
        self.root.title("Stock Portfolio Tracker")
        self.root.geometry("840x820")
        self.root.minsize(840, 820)
        self.root.resizable(True, True)
        self._setup_style()

        self._create_summary_frame()
        self._create_table_frame()
        self._create_controls_frame()
        self._create_allocation_frame()
        self._refresh_ui()

    def _setup_style(self) -> None:
        self.root.configure(bg="#212121")
        self.style = ttk.Style(self.root)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        self.style.configure("Dark.TFrame", background="#212121")
        self.style.configure("Dark.TLabelframe", background="#212121", bordercolor="#333333")
        self.style.configure("Dark.TLabelframe.Label", background="#212121", foreground="#ffffff")
        self.style.configure("Dark.TLabel", background="#212121", foreground="#ffffff")
        self.style.configure("Dark.TButton", background="#2f2f2f", foreground="#ffffff")
        self.style.map("Dark.TButton", background=[("active", "#3d3d3d")])
        self.style.configure("Dark.TEntry", fieldbackground="#2f2f2f", background="#2f2f2f", foreground="#ffffff")
        self.style.configure("Dark.Treeview", background="#242424", fieldbackground="#242424", foreground="#ffffff", bordercolor="#333333", rowheight=24)
        self.style.configure("Dark.Treeview.Heading", background="#2f2f2f", foreground="#ffffff")
        self.style.configure("Dark.Vertical.TScrollbar", background="#212121", troughcolor="#2b2b2b", arrowcolor="#ffffff")

    def _create_summary_frame(self) -> None:
        summary_frame = ttk.LabelFrame(self.root, text="Portfolio Summary", style="Dark.TLabelframe")
        summary_frame.place(x=10, y=10, width=800, height=140)

        self.total_value_var = tk.StringVar()
        self.total_cost_var = tk.StringVar()
        self.profit_loss_var = tk.StringVar()
        self.fetch_status_var = tk.StringVar()

        labels = [
            ("Total Market Value", self.total_value_var),
            ("Total Cost Basis", self.total_cost_var),
            ("Profit / Loss", self.profit_loss_var),
        ]

        for index, (text, variable) in enumerate(labels):
            ttk.Label(summary_frame, text=text, style="Dark.TLabel").grid(row=0, column=index, padx=20, pady=10, sticky="w")
            ttk.Label(summary_frame, textvariable=variable, font=(None, 12, "bold"), style="Dark.TLabel").grid(
                row=1, column=index, padx=20, pady=5, sticky="w"
            )

        ttk.Button(summary_frame, text="Fetch Prices", style="Dark.TButton", command=self._fetch_online_prices).grid(
            row=0, column=3, rowspan=2, padx=20, pady=10, sticky="e"
        )
        ttk.Label(summary_frame, textvariable=self.fetch_status_var, style="Dark.TLabel").grid(
            row=2, column=0, columnspan=4, padx=20, pady=(0, 8), sticky="w"
        )

    def _create_table_frame(self) -> None:
        table_frame = ttk.LabelFrame(self.root, text="Holdings", style="Dark.TLabelframe")
        table_frame.place(x=10, y=140, width=520, height=280)

        columns = ("symbol", "shares", "cost", "current", "value", "pl")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse", style="Dark.Treeview")
        self.tree.heading("symbol", text="Symbol")
        self.tree.heading("shares", text="Shares")
        self.tree.heading("cost", text="Cost / Share")
        self.tree.heading("current", text="Current Price")
        self.tree.heading("value", text="Value")
        self.tree.heading("pl", text="P / L")

        self.tree.column("symbol", width=100, anchor="center")
        self.tree.column("shares", width=90, anchor="center")
        self.tree.column("cost", width=125, anchor="center")
        self.tree.column("current", width=125, anchor="center")
        self.tree.column("value", width=125, anchor="center")
        self.tree.column("pl", width=130, anchor="center")

        self.tree.pack(fill="both", expand=True, padx=8, pady=8)
        self.tree.bind("<Double-1>", self._on_symbol_double_click)

    def _create_controls_frame(self) -> None:
        controls_frame = ttk.Frame(self.root, style="Dark.TFrame")
        controls_frame.place(x=10, y=520, width=800, height=170)

        ttk.Label(controls_frame, text="Add New Position:", style="Dark.TLabel").grid(row=0, column=0, columnspan=5, padx=10, pady=4, sticky="w")

        ttk.Label(controls_frame, text="Symbol:", style="Dark.TLabel").grid(row=4, column=0, sticky="e", padx=10, pady=4)
        self.new_symbol_var = tk.StringVar()
        ttk.Entry(controls_frame, textvariable=self.new_symbol_var, width=15, style="Dark.TEntry").grid(row=4, column=1, sticky="w", padx=10, pady=4)

        ttk.Label(controls_frame, text="Shares:", style="Dark.TLabel").grid(row=4, column=2, sticky="e", padx=10, pady=4)
        self.new_shares_var = tk.StringVar()
        ttk.Entry(controls_frame, textvariable=self.new_shares_var, width=15, style="Dark.TEntry").grid(row=4, column=3, sticky="w", padx=10, pady=4)

        ttk.Label(controls_frame, text="Cost / Share:", style="Dark.TLabel").grid(row=5, column=0, sticky="e", padx=10, pady=4)
        self.new_cost_var = tk.StringVar()
        ttk.Entry(controls_frame, textvariable=self.new_cost_var, width=15, style="Dark.TEntry").grid(row=5, column=1, sticky="w", padx=10, pady=4)

        ttk.Label(controls_frame, text="Current Price:", style="Dark.TLabel").grid(row=5, column=2, sticky="e", padx=10, pady=4)
        self.new_current_var = tk.StringVar()
        ttk.Entry(controls_frame, textvariable=self.new_current_var, width=15, style="Dark.TEntry").grid(row=5, column=3, sticky="w", padx=10, pady=4)

        ttk.Button(controls_frame, text="Add Position", style="Dark.TButton", command=self._add_position).grid(
            row=5, column=4, padx=10, pady=4
        )

        self.action_status_var = tk.StringVar()
        ttk.Label(controls_frame, textvariable=self.action_status_var, style="Dark.TLabel").grid(
            row=6, column=0, columnspan=5, padx=10, pady=(8, 0), sticky="w"
        )

    def _create_allocation_frame(self) -> None:
        allocation_frame = ttk.LabelFrame(self.root, text="Allocation", style="Dark.TLabelframe")
        allocation_frame.place(x=540, y=140, width=270, height=280)

        self.allocation_canvas = tk.Canvas(
            allocation_frame,
            width=250,
            height=250,
            bg="#1f1f1f",
            highlightthickness=0,
        )
        self.allocation_canvas.pack(fill="both", expand=True, padx=8, pady=8)

    def _draw_allocation_chart(self, allocation_items: List[dict]) -> None:
        self.allocation_canvas.delete("all")
        width = 250
        height = 250
        radius = min(width, height) * 0.38
        center_x = width * 0.43
        center_y = height * 0.5

        if not allocation_items:
            self.allocation_canvas.create_text(
                width / 2,
                height / 2,
                text="No allocation data",
                fill="#ffffff",
                font=("Arial", 10),
            )
            return

        colors = ["#4caf50", "#2196f3", "#ff9800", "#9c27b0", "#f44336", "#00bcd4", "#cddc39", "#e91e63"]
        start_angle = 0
        for index, item in enumerate(allocation_items):
            extent = item["percent"] * 3.6
            color = colors[index % len(colors)]
            self.allocation_canvas.create_arc(
                center_x - radius,
                center_y - radius,
                center_x + radius,
                center_y + radius,
                start=start_angle,
                extent=extent,
                fill=color,
                outline="#212121",
            )
            start_angle += extent

        legend_x = width * 0.73
        legend_y = 20
        for index, item in enumerate(allocation_items):
            color = colors[index % len(colors)]
            label = f"{item['symbol']} {item['percent']:.0f}%"
            y_position = legend_y + index * 22
            self.allocation_canvas.create_rectangle(
                legend_x,
                y_position,
                legend_x + 12,
                y_position + 12,
                fill=color,
                outline=color,
            )
            self.allocation_canvas.create_text(
                legend_x + 16,
                y_position + 6,
                anchor="w",
                text=label,
                fill="#ffffff",
                font=("Arial", 8),
            )

    def _refresh_ui(self) -> None:
        self._refresh_summary()
        self._refresh_table()
        self._refresh_allocation()

    def _refresh_summary(self) -> None:
        self.total_value_var.set(format_currency(self.portfolio.total_value()))
        self.total_cost_var.set(format_currency(self.portfolio.total_cost()))
        profit_loss = self.portfolio.profit_loss()
        self.profit_loss_var.set(format_currency(profit_loss))

    def _refresh_table(self) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)

        for index, position in enumerate(self.portfolio.positions):
            value = position.shares * position.current_price
            cost = position.shares * position.cost_per_share
            change = value - cost
            self.tree.insert(
                "",
                "end",
                iid=index,
                values=(
                    position.symbol,
                    f"{position.shares:.2f}",
                    format_currency(position.cost_per_share),
                    f"{position.current_price:.2f}",
                    format_currency(value),
                    format_currency(change),
                ),
            )

    def _refresh_allocation(self) -> None:
        allocation_items = self.portfolio.allocation()
        self._draw_allocation_chart(allocation_items)

    def _on_symbol_double_click(self, event: tk.Event) -> None:
        item_id = self.tree.identify_row(event.y)
        if not item_id:
            return

        symbol = self.tree.set(item_id, "symbol")
        if not symbol:
            return

        self.fetch_status_var.set(f"Loading chart for {symbol}...")
        self.root.update_idletasks()

        chart_window, chart_canvas = self._open_chart_window(symbol)
        thread = threading.Thread(
            target=self._load_price_chart,
            args=(symbol, chart_window, chart_canvas),
            daemon=True,
        )
        thread.start()

    def _open_chart_window(self, symbol: str):
        chart_window = tk.Toplevel(self.root)
        chart_window.title(f"{symbol} Price Chart")
        chart_window.configure(bg="#212121")
        chart_window.geometry("620x420")
        chart_window.minsize(620, 420)

        header = ttk.Label(chart_window, text=f"{symbol} Price Chart", style="Dark.TLabel", font=(None, 12, "bold"))
        header.pack(pady=(10, 0))

        chart_canvas = tk.Canvas(chart_window, bg="#1f1f1f", highlightthickness=0)
        chart_canvas.pack(fill="both", expand=True, padx=10, pady=10)
        chart_canvas.create_text(
            310,
            210,
            text="Loading chart...",
            fill="#ffffff",
            font=("Arial", 12),
        )
        return chart_window, chart_canvas

    def _load_price_chart(self, symbol: str, chart_window: tk.Toplevel, chart_canvas: tk.Canvas) -> None:
        history = self._fetch_price_history(symbol)

        def update_chart():
            if not chart_window.winfo_exists():
                return
            if history:
                self._draw_price_chart(chart_canvas, symbol, history)
                self.fetch_status_var.set(f"Chart shown for {symbol}")
            else:
                chart_canvas.delete("all")
                chart_canvas.create_text(
                    chart_canvas.winfo_width() / 2,
                    chart_canvas.winfo_height() / 2,
                    text="Chart unavailable",
                    fill="#ffffff",
                    font=("Arial", 12),
                )
                self.fetch_status_var.set(f"Chart unavailable for {symbol}")

        self.root.after(0, update_chart)

    def _fetch_price_history(self, symbol: str) -> List[tuple[str, float]]:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1mo&interval=1d"
        data = self._fetch_json(url, timeout=5)
        if not data:
            url = f"https://query2.finance.yahoo.com/v8/finance/chart/{symbol}?range=1mo&interval=1d"
            data = self._fetch_json(url, timeout=5)
        if not data:
            return []

        chart = data.get("chart", {})
        results = chart.get("result")
        if not results:
            return []

        result = results[0]
        timestamps = result.get("timestamp", [])
        quote = result.get("indicators", {}).get("quote", [])
        if not timestamps or not quote:
            return []

        closes = quote[0].get("close", [])
        history = []
        for ts, close in zip(timestamps, closes):
            if close is None:
                continue
            date = datetime.datetime.fromtimestamp(ts).strftime("%b %d")
            history.append((date, float(close)))

        return history

    def _show_price_chart(self, symbol: str, history: List[tuple[str, float]]) -> None:
        chart_window = tk.Toplevel(self.root)
        chart_window.title(f"{symbol} Price Chart")
        chart_window.configure(bg="#212121")
        chart_window.geometry("620x420")
        chart_window.minsize(620, 420)

        header = ttk.Label(chart_window, text=f"{symbol} Price Chart", style="Dark.TLabel", font=(None, 12, "bold"))
        header.pack(pady=(10, 0))

        chart_canvas = tk.Canvas(chart_window, bg="#1f1f1f", highlightthickness=0)
        chart_canvas.pack(fill="both", expand=True, padx=10, pady=10)
        self._draw_price_chart(chart_canvas, symbol, history)

    def _draw_price_chart(self, canvas: tk.Canvas, symbol: str, history: List[tuple[str, float]]) -> None:
        canvas.delete("all")
        canvas.update_idletasks()
        width = canvas.winfo_width() or int(canvas.winfo_reqwidth() or 560)
        height = canvas.winfo_height() or int(canvas.winfo_reqheight() or 360)
        margin = 40
        chart_width = width - margin * 2
        chart_height = height - margin * 2

        if not history:
            canvas.create_text(
                width / 2,
                height / 2,
                text="No price history available",
                fill="#ffffff",
                font=("Arial", 12),
            )
            return

        values = [value for _, value in history]
        dates = [date for date, _ in history]
        max_price = max(values)
        min_price = min(values)
        price_range = max_price - min_price if max_price != min_price else max_price * 0.05

        canvas.create_text(width / 2, 18, text=f"{symbol} - last {len(history)} days", fill="#ffffff", font=("Arial", 11, "bold"))
        canvas.create_line(margin, margin, margin, height - margin, fill="#777777")
        canvas.create_line(margin, height - margin, width - margin, height - margin, fill="#777777")

        points = []
        for index, value in enumerate(values):
            x = margin + (index / (len(values) - 1 if len(values) > 1 else 1)) * chart_width
            y = height - margin - ((value - min_price) / price_range) * chart_height
            points.append((x, y))

        for line_index in range(len(points) - 1):
            x1, y1 = points[line_index]
            x2, y2 = points[line_index + 1]
            canvas.create_line(x1, y1, x2, y2, fill="#4caf50", width=2)

        for x, y in points:
            canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#bbdefb", outline="#ffffff")

        canvas.create_text(margin + 10, margin + 10, anchor="nw", text=f"High: {format_currency(max_price)}", fill="#ffffff", font=("Arial", 9))
        canvas.create_text(margin + 10, margin + 26, anchor="nw", text=f"Low: {format_currency(min_price)}", fill="#ffffff", font=("Arial", 9))

        label_count = min(len(dates), 5)
        for i in range(label_count):
            index = int(i * (len(dates) - 1) / (label_count - 1)) if label_count > 1 else 0
            x = margin + (index / (len(values) - 1 if len(values) > 1 else 1)) * chart_width
            canvas.create_text(x, height - margin + 12, text=dates[index], fill="#bbbbbb", font=("Arial", 8), anchor="n")

    def _add_position(self) -> None:
        symbol = self.new_symbol_var.get().strip().upper()
        if not symbol:
            self.action_status_var.set("Please enter a symbol.")
            return

        try:
            shares = float(self.new_shares_var.get())
        except ValueError:
            self.action_status_var.set("Please enter a valid shares quantity.")
            return

        if shares <= 0:
            self.action_status_var.set("Shares must be greater than zero.")
            return

        try:
            cost = float(self.new_cost_var.get()) if self.new_cost_var.get().strip() else 0.0
        except ValueError:
            self.action_status_var.set("Please enter a valid cost per share or leave blank.")
            return

        try:
            current = float(self.new_current_var.get()) if self.new_current_var.get().strip() else 0.0
        except ValueError:
            self.action_status_var.set("Please enter a valid current price or leave blank.")
            return

        if cost < 0 or current < 0:
            self.action_status_var.set("Cost and current price cannot be negative.")
            return

        new_position = Position(symbol=symbol, shares=shares, cost_per_share=cost, current_price=current)
        self.portfolio.positions.append(new_position)
        self.portfolio.save_to_file(POSITIONS_FILE)
        self.new_symbol_var.set("")
        self.new_shares_var.set("")
        self.new_cost_var.set("")
        self.new_current_var.set("")
        self.action_status_var.set(f"Added {symbol} position.")
        self._refresh_ui()

    def _build_request(self, source_url: str) -> urllib.request.Request:
        return urllib.request.Request(
            source_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://finance.yahoo.com/",
            },
        )

    def _fetch_json(self, source_url: str, timeout: int = 10):
        request = self._build_request(source_url)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.URLError as exc:
            self.fetch_status_var.set(f"Fetch failed: {exc.reason if hasattr(exc, 'reason') else exc}")
            return None
        except json.JSONDecodeError:
            self.fetch_status_var.set("Fetch failed: invalid response")
            return None

    def _parse_price_string(self, text: str):
        if not isinstance(text, str):
            return None
        cleaned = text.replace("$", "").replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None

    def _fetch_prices_nasdaq(self, symbols):
        prices = {}
        for symbol in symbols:
            url = f"https://api.nasdaq.com/api/quote/{symbol}/info?assetclass=stocks"
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "application/json, text/plain, */*",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Referer": "https://www.nasdaq.com/",
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    data = json.load(response)
            except urllib.error.URLError:
                continue
            if not data:
                continue

            primary = data.get("data", {}).get("primaryData", {})
            price = self._parse_price_string(primary.get("lastSalePrice"))
            if price is not None:
                prices[symbol] = price

        return prices

    def _get_price_from_yahoo_item(self, item: dict):
        for key in (
            "regularMarketPrice",
            "postMarketPrice",
            "preMarketPrice",
            "ask",
            "bid",
            "regularMarketPreviousClose",
        ):
            value = item.get(key)
            if isinstance(value, (int, float)):
                return float(value)
        return None

    def _fetch_online_prices(self) -> None:
        symbols = [position.symbol for position in self.portfolio.positions if position.symbol]
        if not symbols:
            return

        self.fetch_status_var.set("Fetching prices... Please wait.")
        self.root.update_idletasks()
        query = ",".join(symbols)

        price_map = {}

        def update_price_map_from_yahoo(data):
            results = data.get("quoteResponse", {}).get("result", []) if data else []
            for item in results:
                symbol = item.get("symbol")
                if symbol:
                    price = self._get_price_from_yahoo_item(item)
                    if isinstance(price, (int, float)):
                        price_map[symbol] = price

        yahoo_url = f"https://query1.finance.yahoo.com/v7/finance/quote?symbols={query}"
        data = self._fetch_json(yahoo_url)
        update_price_map_from_yahoo(data)

        missing_symbols = [symbol for symbol in symbols if symbol not in price_map]
        if missing_symbols:
            yahoo_alt_url = f"https://query2.finance.yahoo.com/v7/finance/quote?symbols={','.join(missing_symbols)}"
            self.fetch_status_var.set("Retrying missing symbols with alternate endpoint... Please wait.")
            self.root.update_idletasks()
            data = self._fetch_json(yahoo_alt_url)
            update_price_map_from_yahoo(data)
            missing_symbols = [symbol for symbol in symbols if symbol not in price_map]

        if missing_symbols:
            self.fetch_status_var.set("Using Nasdaq fallback for missing symbols... Please wait.")
            self.root.update_idletasks()
            fallback_prices = self._fetch_prices_nasdaq(missing_symbols)
            price_map.update(fallback_prices)

        if not price_map:
            self.fetch_status_var.set("Fetch failed: no prices returned")
            return

        updated = False
        for position in self.portfolio.positions:
            price = price_map.get(position.symbol)
            if isinstance(price, (int, float)):
                position.current_price = price
                updated = True

        if updated:
            self._refresh_ui()
            self.portfolio.save_to_file(POSITIONS_FILE)
            self.fetch_status_var.set("Prices updated")
        else:
            self.fetch_status_var.set("Fetch completed: no prices updated")


def main() -> None:
    initial_positions = [
        Position(symbol="AAPL", shares=12, cost_per_share=145.2, current_price=178.49),
        Position(symbol="MSFT", shares=8, cost_per_share=250.1, current_price=324.8),
        Position(symbol="TSLA", shares=5, cost_per_share=720.0, current_price=645.1),
    ]

    portfolio = Portfolio.load_from_file(POSITIONS_FILE)
    if not portfolio.positions:
        portfolio = Portfolio(initial_positions)
        portfolio.save_to_file(POSITIONS_FILE)

    root = tk.Tk()
    ui = PortfolioUI(root, portfolio)
    root.mainloop()


if __name__ == "__main__":
    main()
