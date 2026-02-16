/* Dashboard Café – Frontend interactivo con Chart.js */

(function () {
    "use strict";

    var BASE = "public/";

    /* ---- Paleta café ---- */
    var C = {
        primary: "#6F4E37",
        secondary: "#A0522D",
        accent: "#D2691E",
        light: "#DEB887",
        cream: "#FFF8F0",
        dark: "#3E2723",
        green: "#2E7D32",
        blue: "#1565C0",
        red: "#C62828",
    };

    var BAR_COLORS = [
        "#6F4E37", "#A0522D", "#D2691E", "#CD853F", "#DEB887",
        "#8B4513", "#D2B48C", "#BC8F8F", "#F4A460", "#DAA520",
    ];

    /* ---- Fetch helper ---- */
    function fetchJSON(file) {
        return fetch(BASE + file).then(function (r) {
            if (!r.ok) throw new Error("No se pudo cargar " + file);
            return r.json();
        });
    }

    /* ---- Escape HTML ---- */
    function esc(s) {
        var d = document.createElement("div");
        d.textContent = s;
        return d.innerHTML;
    }

    /* ---- Formato periodo ---- */
    function formatPeriodo(meta) {
        if (meta.periodo_corto && meta.periodo_corto !== "Sin datos") {
            return "Actualizado: " + meta.periodo_corto;
        }
        if (meta.timestamp) {
            return "Generado: " + new Date(meta.timestamp).toLocaleDateString("es-PE");
        }
        return "";
    }

    /* ---- Render KPIs ---- */
    function renderKPIs(kpis) {
        var grid = document.getElementById("kpi-grid");
        grid.innerHTML = "";
        kpis.forEach(function (kpi) {
            var card = document.createElement("div");
            card.className = "kpi-card" + (kpi.disponible ? "" : " unavailable");

            var detailHtml = "";
            // Si es top_mercados con desglose, mostrar lista
            if (kpi.id === "top_mercados" && kpi.desglose && kpi.desglose.length > 0) {
                detailHtml = kpi.desglose.map(function(d) {
                    return esc(d.pais) + " (" + d.participacion_pct + "%)";
                }).join(", ");
            } else {
                detailHtml = esc(kpi.detalle || "");
            }

            card.innerHTML =
                '<div class="kpi-title">' + esc(kpi.titulo) + "</div>" +
                '<div class="kpi-value">' + esc(kpi.valor) + "</div>" +
                '<div class="kpi-unit">' + esc(kpi.unidad || "") + "</div>" +
                '<div class="kpi-detail">' + detailHtml + "</div>";
            grid.appendChild(card);
        });
    }

    /* ---- Render Insights ---- */
    function renderInsights(insights) {
        var list = document.getElementById("insights-list");
        list.innerHTML = "";
        if (!insights || insights.length === 0) {
            list.innerHTML = "<li>Sin hallazgos disponibles.</li>";
            return;
        }
        insights.forEach(function (text) {
            var li = document.createElement("li");
            li.textContent = text;
            list.appendChild(li);
        });
    }

    /* ============================================================
       CHARTS INTERACTIVOS (Chart.js)
       ============================================================ */

    var chartInstances = {};

    function destroyChart(id) {
        if (chartInstances[id]) {
            chartInstances[id].destroy();
            delete chartInstances[id];
        }
    }

    /* ---- Chart 1: Exportaciones mensuales (barras + línea) ---- */
    function renderChartMonthly(data) {
        if (!data || !data.labels) return;
        destroyChart("chart-monthly");

        var ctx = document.getElementById("chart-monthly").getContext("2d");
        var datasets = [
            {
                label: "Volumen (TM)",
                type: "bar",
                data: data.volumen_tm,
                backgroundColor: C.primary + "CC",
                borderColor: C.primary,
                borderWidth: 1,
                borderRadius: 4,
                yAxisID: "y",
                order: 2,
            },
        ];

        if (data.precio_fob_usd_kg && data.precio_fob_usd_kg.some(function(v) { return v !== null; })) {
            datasets.push({
                label: "Precio FOB (USD/kg)",
                type: "line",
                data: data.precio_fob_usd_kg,
                borderColor: C.accent,
                backgroundColor: C.accent + "33",
                pointBackgroundColor: C.accent,
                pointRadius: 4,
                pointHoverRadius: 6,
                borderWidth: 2.5,
                tension: 0.3,
                yAxisID: "y1",
                order: 1,
            });
        }

        chartInstances["chart-monthly"] = new Chart(ctx, {
            data: {
                labels: data.labels,
                datasets: datasets,
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: "index", intersect: false },
                plugins: {
                    tooltip: {
                        callbacks: {
                            label: function(ctx) {
                                var val = ctx.parsed.y;
                                if (ctx.dataset.yAxisID === "y1") return ctx.dataset.label + ": US$ " + val.toFixed(2) + "/kg";
                                return ctx.dataset.label + ": " + val.toLocaleString("es-PE") + " TM";
                            }
                        }
                    },
                    legend: { position: "top", labels: { usePointStyle: true, padding: 15 } }
                },
                scales: {
                    x: {
                        ticks: { maxRotation: 45, font: { size: 10 } },
                        grid: { display: false }
                    },
                    y: {
                        type: "linear",
                        position: "left",
                        title: { display: true, text: "Volumen (TM)", color: C.primary },
                        ticks: {
                            color: C.primary,
                            callback: function(v) { return v.toLocaleString("es-PE"); }
                        },
                        grid: { color: "#E0D5C822" }
                    },
                    y1: {
                        type: "linear",
                        position: "right",
                        title: { display: true, text: "Precio FOB (USD/kg)", color: C.accent },
                        ticks: {
                            color: C.accent,
                            callback: function(v) { return "$" + v.toFixed(2); }
                        },
                        grid: { drawOnChartArea: false }
                    }
                }
            }
        });
    }

    /* ---- Chart 2: Top destinos (barras horizontales) ---- */
    function renderChartDestinations(data) {
        if (!data || !data.paises) return;
        destroyChart("chart-destinations");

        var ctx = document.getElementById("chart-destinations").getContext("2d");
        var paises = data.paises.slice().reverse();
        var valores = data.valor_fob_mm.slice().reverse();
        var colors = BAR_COLORS.slice(0, paises.length).reverse();

        chartInstances["chart-destinations"] = new Chart(ctx, {
            type: "bar",
            data: {
                labels: paises,
                datasets: [{
                    label: "Valor FOB (M USD)",
                    data: valores,
                    backgroundColor: colors.map(function(c) { return c + "CC"; }),
                    borderColor: colors,
                    borderWidth: 1,
                    borderRadius: 4,
                }]
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: function(ctx) {
                                return "US$ " + ctx.parsed.x.toFixed(1) + " M";
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        title: { display: true, text: "Millones USD" },
                        ticks: { callback: function(v) { return "$" + v + "M"; } },
                        grid: { color: "#E0D5C833" }
                    },
                    y: {
                        ticks: { font: { size: 11 } },
                        grid: { display: false }
                    }
                }
            }
        });
    }

    /* ---- Chart 3: Producción regional ---- */
    function renderChartRegions(data) {
        if (!data || !data.regiones) return;
        destroyChart("chart-regions");

        var ctx = document.getElementById("chart-regions").getContext("2d");
        var regiones = data.regiones.slice().reverse();
        var produccion = data.produccion_tm.slice().reverse();
        var colors = BAR_COLORS.slice(0, regiones.length).reverse();

        chartInstances["chart-regions"] = new Chart(ctx, {
            type: "bar",
            data: {
                labels: regiones,
                datasets: [{
                    label: "Producción (TM)",
                    data: produccion,
                    backgroundColor: colors.map(function(c) { return c + "AA"; }),
                    borderColor: colors,
                    borderWidth: 1,
                    borderRadius: 4,
                }]
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: function(ctx) {
                                return ctx.parsed.x.toLocaleString("es-PE") + " TM";
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        title: { display: true, text: "Toneladas" },
                        ticks: { callback: function(v) { return v.toLocaleString("es-PE"); } },
                        grid: { color: "#E0D5C833" }
                    },
                    y: {
                        ticks: { font: { size: 11 } },
                        grid: { display: false }
                    }
                }
            }
        });
    }

    /* ---- Chart 4: Evolución de precios ---- */
    function renderChartPrices(data) {
        if (!data || !data.labels) return;
        destroyChart("chart-prices");

        var ctx = document.getElementById("chart-prices").getContext("2d");
        var datasets = [
            {
                label: "Precio internacional (futuros, USD/kg)",
                data: data.precio_intl_usd_kg,
                borderColor: C.blue,
                backgroundColor: C.blue + "1A",
                pointRadius: 0,
                pointHoverRadius: 5,
                borderWidth: 2.5,
                tension: 0.3,
                fill: true,
            }
        ];

        if (data.precio_fob_usd_kg && data.precio_fob_usd_kg.some(function(v) { return v !== null; })) {
            datasets.push({
                label: "Precio FOB exportación (USD/kg)",
                data: data.precio_fob_usd_kg,
                borderColor: C.accent,
                backgroundColor: C.accent + "1A",
                pointBackgroundColor: C.accent,
                pointRadius: 5,
                pointHoverRadius: 7,
                borderWidth: 2.5,
                tension: 0.3,
                fill: false,
                spanGaps: true,
            });
        }

        chartInstances["chart-prices"] = new Chart(ctx, {
            type: "line",
            data: {
                labels: data.labels,
                datasets: datasets,
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: "index", intersect: false },
                plugins: {
                    tooltip: {
                        callbacks: {
                            label: function(ctx) {
                                if (ctx.parsed.y == null) return null;
                                return ctx.dataset.label + ": US$ " + ctx.parsed.y.toFixed(2) + "/kg";
                            }
                        }
                    },
                    legend: { position: "top", labels: { usePointStyle: true, padding: 15 } }
                },
                scales: {
                    x: {
                        ticks: {
                            maxRotation: 45,
                            font: { size: 10 },
                            autoSkip: true,
                            maxTicksLimit: 14
                        },
                        grid: { display: false }
                    },
                    y: {
                        title: { display: true, text: "USD / kg" },
                        ticks: {
                            callback: function(v) { return "$" + v.toFixed(2); }
                        },
                        grid: { color: "#E0D5C833" }
                    }
                }
            }
        });
    }

    /* ============================================================
       INIT
       ============================================================ */

    function init() {
        // Cargar meta, kpis, insights, chart_data en paralelo
        Promise.all([
            fetchJSON("meta.json").catch(function() { return null; }),
            fetchJSON("kpis.json").catch(function() { return []; }),
            fetchJSON("insights.json").catch(function() { return []; }),
            fetchJSON("chart_data.json").catch(function() { return {}; }),
        ]).then(function(results) {
            var meta = results[0];
            var kpis = results[1];
            var insights = results[2];
            var chartData = results[3];

            // Meta
            if (meta) {
                document.getElementById("updated").textContent = formatPeriodo(meta);
            } else {
                document.getElementById("updated").textContent = "Metadata no disponible";
            }

            // KPIs
            renderKPIs(kpis);

            // Insights
            renderInsights(insights);

            // Charts interactivos
            renderChartMonthly(chartData.monthly_exports);
            renderChartDestinations(chartData.top_destinations);
            renderChartRegions(chartData.produccion_regional);
            renderChartPrices(chartData.price_evolution);

        }).catch(function(err) {
            console.error("Error inicializando dashboard:", err);
        });
    }

    document.addEventListener("DOMContentLoaded", init);
})();
