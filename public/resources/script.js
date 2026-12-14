    function formatInterval(value) {
      const start = new Date(value);
      if (Number.isNaN(start.getTime())) throw new Error("Ora prognozei din result.json nu este validă.");
      const end = new Date(start.getTime() + 60 * 60 * 1000);
      const date = new Intl.DateTimeFormat("ro-RO", {
        timeZone: "Europe/Bucharest", day: "numeric", month: "long", year: "numeric"
      }).format(start);
      const hour = new Intl.DateTimeFormat("ro-RO", {
        timeZone: "Europe/Bucharest", hour: "2-digit", minute: "2-digit", hourCycle: "h23"
      });
      return `${date} · ${hour.format(start)}–${hour.format(end)} · Prognoza`;
    }

    function gaugeArcPath(startAngle, endAngle) {
      const cx = 160, cy = 150, radius = 115;
      const point = angle => {
        const radians = angle * Math.PI / 180;
        return [cx + radius * Math.cos(radians), cy - radius * Math.sin(radians)];
      };
      const [x1, y1] = point(startAngle);
      const [x2, y2] = point(endAngle);
      return `M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${radius} ${radius} 0 0 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`;
    }

    function animateGauge(consumption, maximum, consumptionSteps) {
      const minimum = 4000;
      const steps = consumptionSteps;
      const bounds = [minimum, Number(steps.green), Number(steps.yellow), Number(steps.orange), maximum];
      const range = maximum - minimum;
      const segments = ["gaugeGreen", "gaugeYellow", "gaugeOrange", "gaugeRed"];
      segments.forEach((id, index) => {
        const startAngle = 180 - (bounds[index] - minimum) / range * 180;
        const endAngle = 180 - (bounds[index + 1] - minimum) / range * 180;
        document.getElementById(id).setAttribute("d", gaugeArcPath(startAngle, endAngle));
      });

      const formatter = new Intl.NumberFormat("ro-RO", { maximumFractionDigits: 0 });
      document.getElementById("gaugeMinLabel").textContent = `${formatter.format(minimum)} MW`;
      document.getElementById("gaugeMaxLabel").textContent = `${formatter.format(maximum)} MW`;
      const valueText = document.getElementById("gaugeValue");
      const needle = document.getElementById("gaugeNeedle");
      const fraction = Math.max(0, Math.min(1, (consumption - minimum) / range));
      const targetAngle = -90 + fraction * 180;
      const started = performance.now();
      const duration = 1350;
      const idleStarts = started + duration;

      function idle(now) {
        const sway = Math.sin((now - idleStarts) / 900) * 2.4;
        needle.setAttribute("transform", `rotate(${targetAngle + sway} 160 150)`);
        requestAnimationFrame(idle);
      }
      function animate(now) {
        const progress = Math.min(1, (now - started) / duration);
        const eased = 1 - Math.pow(1 - progress, 3);
        const angle = -90 + (targetAngle + 90) * eased;
        needle.setAttribute("transform", `rotate(${angle} 160 150)`);
        valueText.textContent = formatter.format(consumption * eased);
        if (progress < 1) requestAnimationFrame(animate);
        else requestAnimationFrame(idle);
      }
      requestAnimationFrame(animate);
    }

    function showStatus(result, config) {
      const greenStep = Number(config.consumptionSteps?.green);
      const yellowStep = Number(config.consumptionSteps?.yellow);
      const orangeStep = Number(config.consumptionSteps?.orange);
      const consumption = Number(result.estimatedConsumption);
      if (!result.predictionHour || !Number.isFinite(consumption) || !Number.isFinite(greenStep) || !Number.isFinite(yellowStep) || !Number.isFinite(orangeStep) || !(greenStep < yellowStep && yellowStep < orangeStep)) {
        throw new Error("Verifică valorile din result.json și pragurile ordonate din resources/config.json.");
      }
      const forcedCodeType = window.location.hash.slice(1).trim().toLowerCase();
      const codeType = ["green", "yellow", "orange", "red"].includes(forcedCodeType)
        ? forcedCodeType
        : consumption < greenStep ? "green" : consumption < yellowStep ? "yellow" : consumption < orangeStep ? "orange" : "red";
      const status = config.statusCodes?.[codeType];
      if (!status) throw new Error(`Lipsește configurația pentru codul ${codeType}.`);
      const start = new Date(result.predictionHour);
      if (Number.isNaN(start.getTime())) throw new Error("Ora prognozei din result.json nu este validă.");
      const end = new Date(start.getTime() + 60 * 60 * 1000);
      const date = new Intl.DateTimeFormat("ro-RO", {
        timeZone: "Europe/Bucharest", day: "numeric", month: "long", year: "numeric"
      }).format(start);
      const hour = new Intl.DateTimeFormat("ro-RO", {
        timeZone: "Europe/Bucharest", hour: "2-digit", minute: "2-digit", hourCycle: "h23"
      });
      document.getElementById("period").textContent = formatInterval(result.predictionHour);
      document.getElementById("statusName").textContent = status.code;
      document.getElementById("statusSubtitle").textContent = status.subtitle;
      document.getElementById("recommendation").textContent = status.recommendation;
      const gaugeMaximum = Math.max(9000, orangeStep + 1000);
      animateGauge(consumption, gaugeMaximum, config.consumptionSteps);
      const panel = document.getElementById("statusPanel");
      panel.style.setProperty("--tone-bg", status.colors.bg);
      panel.style.setProperty("--tone-border", status.colors.border);
      panel.style.setProperty("--tone-ink", status.colors.ink);
      document.body.style.setProperty("--page-accent", status.colors.accent);
      document.getElementById("statusContent").hidden = false;
      document.getElementById("loading").hidden = true;
    }

    async function loadStatus() {
      const error = document.getElementById("error");
      try {
        const [resultResponse, configResponse] = await Promise.all([
          fetch("./resources/result.json", { cache: "no-store" }),
          fetch("./resources/config.json", { cache: "no-store" })
        ]);
        if (!resultResponse.ok || !configResponse.ok) {
          throw new Error("Nu am putut încărca resources/result.json și resources/config.json.");
        }
        const [result, config] = await Promise.all([
          resultResponse.json(), configResponse.json()
        ]);
        showStatus(result, config);
      } catch (err) {
        document.getElementById("loading").hidden = true;
        error.textContent = `${err.message} Rulează pagina prin run.bat după generarea fișierelor JSON.`;
        error.hidden = false;
      }
    }
    loadStatus();
  