const DATA_PATHS = ["./data/schedule.json", "./data/schedule.sample.json"];
const STATUS_ORDER = ["current", "upcoming", "completed"];
const STATUS_META = {
  completed: { label: "已完成" },
  current: { label: "当前" },
  upcoming: { label: "未来" },
};
const COUNTRY_CODE_BY_NAME = {
  Argentina: "AR",
  Australia: "AU",
  Austria: "AT",
  Belgium: "BE",
  Brazil: "BR",
  Canada: "CA",
  Chile: "CL",
  China: "CN",
  Croatia: "HR",
  France: "FR",
  Germany: "DE",
  "Great Britain": "GB",
  "Hong Kong, China": "HK",
  Italy: "IT",
  Japan: "JP",
  Kazakhstan: "KZ",
  Mexico: "MX",
  Monaco: "MC",
  Morocco: "MA",
  Netherlands: "NL",
  "New Zealand": "NZ",
  Portugal: "PT",
  Qatar: "QA",
  Romania: "RO",
  "Saudi Arabia": "SA",
  Spain: "ES",
  Sweden: "SE",
  Switzerland: "CH",
  "United States": "US",
};
const MONTH_LABELS = ["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"];

const eventListElement = document.getElementById("event-list");
const statStripElement = document.getElementById("stat-strip");
const tourFilterElement = document.getElementById("tour-filter");
const monthStartInput = document.getElementById("month-start");
const monthEndInput = document.getElementById("month-end");
const monthButtonsElement = document.getElementById("timeline-months");
const timelineRangeLabelElement = document.getElementById("timeline-range-label");
const timelineSliderRangeElement = document.getElementById("timeline-slider-range");

const map = L.map("map", {
  zoomControl: true,
  minZoom: 2,
  maxZoom: 18,
  worldCopyJump: true,
}).setView([20, 0], 2);

const streetLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  maxZoom: 19,
});

const satelliteLayer = L.tileLayer(
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
  {
    attribution:
      'Tiles &copy; Esri, Maxar, Earthstar Geographics, and the GIS User Community',
    maxZoom: 18,
  }
);

streetLayer.addTo(map);

L.control.layers(
  {
    "街道地图": streetLayer,
    "卫星图层": satelliteLayer,
  },
  {},
  {
    position: "topright",
    collapsed: false,
  }
).addTo(map);

const markerLayer = L.layerGroup().addTo(map);
const arrowLayer = L.layerGroup().addTo(map);
const markerIndex = new Map();
const appState = {
  allEvents: [],
  visibleEvents: [],
  meta: {},
  source: "",
  tourFilter: "all",
  rangeStart: 0,
  rangeEnd: 11,
  focusMonth: null,
  selectedStackKey: null,
  selectedEventId: null,
};

const TOUR_META = {
  all: { label: "All" },
  ATP: { label: "ATP" },
  WTA: { label: "WTA" },
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function parseEventDate(value) {
  const parsed = new Date(`${value}T00:00:00`);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

function formatDate(value) {
  const parsed = parseEventDate(value);
  if (!parsed) {
    return value || "待定";
  }

  return new Intl.DateTimeFormat("zh-CN", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(parsed);
}

function getFlagEmoji(country) {
  const code = COUNTRY_CODE_BY_NAME[country];
  if (!code) {
    return "";
  }

  return code
    .toUpperCase()
    .split("")
    .map((character) => String.fromCodePoint(127397 + character.charCodeAt(0)))
    .join("");
}

function formatSurface(value) {
  return value ? value : "场地待补充";
}

function getTourLabel(event) {
  return event.tour || "ATP";
}

function getVenueName(event) {
  return event.venueName || event.venue || "";
}

function buildCityCountryText(event) {
  return `${event.city}${event.country ? `, ${event.country}` : ""}`;
}

function buildLocationLabel(event) {
  const flag = event.country ? getFlagEmoji(event.country) : "";
  const locationText = buildCityCountryText(event);
  return `${locationText}${flag ? ` ${flag}` : ""}`.trim();
}

function getStatusColor(status) {
  if (status === "current") {
    return "#2d8a47";
  }

  if (status === "completed") {
    return "#8f9499";
  }

  return "#e0b11d";
}

function buildMarkerSvg(event) {
  const fill = getStatusColor(event.status);

  if (event.tour === "WTA") {
    return `
      <svg class="map-marker__svg map-marker__svg--wta map-marker__svg--${event.status}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
        <polygon points="12,2 22,21 2,21" fill="${fill}" stroke="rgba(255,255,255,0.96)" stroke-width="3" stroke-linejoin="round"></polygon>
      </svg>
    `;
  }

  return `
    <svg class="map-marker__svg map-marker__svg--atp map-marker__svg--${event.status}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <circle cx="12" cy="12" r="8" fill="${fill}" stroke="rgba(255,255,255,0.96)" stroke-width="4"></circle>
    </svg>
  `;
}

function deriveStatus(event) {
  if (event.status && STATUS_META[event.status]) {
    return event.status;
  }

  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const startDate = parseEventDate(event.startDate);
  const endDate = parseEventDate(event.endDate);

  if (startDate && endDate) {
    if (today < startDate) {
      return "upcoming";
    }

    if (today > endDate) {
      return "completed";
    }

    return "current";
  }

  return "upcoming";
}

function compareByDate(left, right) {
  const leftStart = parseEventDate(left.startDate)?.getTime() ?? 0;
  const rightStart = parseEventDate(right.startDate)?.getTime() ?? 0;
  if (leftStart !== rightStart) {
    return leftStart - rightStart;
  }

  const leftEnd = parseEventDate(left.endDate)?.getTime() ?? 0;
  const rightEnd = parseEventDate(right.endDate)?.getTime() ?? 0;
  return leftEnd - rightEnd;
}

function getEventStartTime(event) {
  return parseEventDate(event.startDate)?.getTime() ?? Number.POSITIVE_INFINITY;
}

function getEventEndTime(event) {
  return parseEventDate(event.endDate)?.getTime() ?? Number.NEGATIVE_INFINITY;
}

function getEventStackKey(event) {
  if (typeof event.lat === "number" && typeof event.lng === "number") {
    return `${event.lat.toFixed(5)},${event.lng.toFixed(5)}`;
  }

  return `${event.city}|${event.country}|${getVenueName(event)}`;
}

function isFlowEligibleEvent(event) {
  return /\b(250|500|1000)\b/.test(event.category || "");
}

function getMarkerZIndex(status) {
  if (status === "current") {
    return 300;
  }

  if (status === "upcoming") {
    return 200;
  }

  return 100;
}

function collectTiedEvents(events, getBoundaryValue) {
  if (events.length === 0) {
    return [];
  }

  const boundaryValue = getBoundaryValue(events[0]);
  return events.filter((event) => getBoundaryValue(event) === boundaryValue);
}

function getFlowConnections(events) {
  if (appState.tourFilter === "all") {
    return [];
  }

  const eligibleEvents = events
    .filter((event) => event.tour === appState.tourFilter && isFlowEligibleEvent(event))
    .sort(compareByDate);

  const currentEvents = eligibleEvents.filter((event) => event.status === "current");
  const connections = [];
  const seen = new Set();

  currentEvents.forEach((currentEvent) => {
    const currentStart = getEventStartTime(currentEvent);
    const currentEnd = getEventEndTime(currentEvent);

    const previousEvents = eligibleEvents
      .filter((event) => event.status === "completed" && getEventEndTime(event) < currentStart)
      .sort((left, right) => getEventEndTime(right) - getEventEndTime(left));

    const nextEvents = eligibleEvents
      .filter((event) => event.status === "upcoming" && getEventStartTime(event) > currentEnd)
      .sort((left, right) => getEventStartTime(left) - getEventStartTime(right));

    const tiedPrevious = collectTiedEvents(previousEvents, getEventEndTime);
    const tiedNext = collectTiedEvents(nextEvents, getEventStartTime);

    tiedPrevious.forEach((fromEvent) => {
      const key = `${fromEvent.id}->${currentEvent.id}:current`;
      if (!seen.has(key)) {
        seen.add(key);
        connections.push({ fromEvent, toEvent: currentEvent, variant: "current" });
      }
    });

    tiedNext.forEach((toEvent) => {
      const key = `${currentEvent.id}->${toEvent.id}:upcoming`;
      if (!seen.has(key)) {
        seen.add(key);
        connections.push({ fromEvent: currentEvent, toEvent, variant: "upcoming" });
      }
    });
  });

  return connections;
}

function sortEvents(events) {
  return [...events].sort((left, right) => {
    const leftOrder = STATUS_ORDER.indexOf(left.status);
    const rightOrder = STATUS_ORDER.indexOf(right.status);
    if (leftOrder !== rightOrder) {
      return leftOrder - rightOrder;
    }

    return compareByDate(left, right);
  });
}

function getMonthIndex(value) {
  const parsed = parseEventDate(value);
  return parsed ? parsed.getMonth() : null;
}

function eventInRange(event, rangeStart, rangeEnd) {
  const startMonth = getMonthIndex(event.startDate);
  const endMonth = getMonthIndex(event.endDate);
  if (startMonth === null || endMonth === null) {
    return true;
  }
  return endMonth >= rangeStart && startMonth <= rangeEnd;
}

function eventInMonth(event, monthIndex) {
  return eventInRange(event, monthIndex, monthIndex);
}

async function loadScheduleData() {
  for (const path of DATA_PATHS) {
    try {
      const response = await fetch(path, { cache: "no-store" });
      if (!response.ok) {
        continue;
      }

      const payload = await response.json();
      if (Array.isArray(payload.tournaments) && payload.tournaments.length === 0) {
        continue;
      }

      return { payload, source: path };
    } catch (error) {
      console.warn(`Failed to load ${path}`, error);
    }
  }

  throw new Error("未找到可用的赛程数据文件。请先运行 Python 抓取脚本生成 data/schedule.json。");
}

function renderStats(events) {
  const counts = STATUS_ORDER.reduce((accumulator, status) => {
    accumulator[status] = events.filter((event) => event.status === status).length;
    return accumulator;
  }, {});

  const tours = {
    ATP: events.filter((event) => event.tour === "ATP").length,
    WTA: events.filter((event) => event.tour === "WTA").length,
  };

  statStripElement.innerHTML = [
    `<span class="stat-pill stat-pill--tour"><span class="mini-legend__shape mini-legend__shape--atp"></span> ATP ${tours.ATP}</span>`,
    `<span class="stat-pill stat-pill--tour"><span class="mini-legend__shape mini-legend__shape--wta"></span> WTA ${tours.WTA}</span>`,
    ...STATUS_ORDER.map((status) => {
    const meta = STATUS_META[status];
    return `
      <span class="stat-pill">
        <span class="dot" style="background:${getStatusColor(status)}"></span>
        ${meta.label} ${counts[status] ?? 0}
      </span>
    `;
  }),
  ].join("");
}

function createEventCard(event, { active = false } = {}) {
  const venueName = getVenueName(event);
  const tourLabel = getTourLabel(event);
  const button = document.createElement("button");
  button.type = "button";
  button.className = "event-card";
  if (active) {
    button.classList.add("event-card--active");
  }

  button.innerHTML = `
    <div class="event-card__top">
      <h3 class="event-card__title">${escapeHtml(event.name)}</h3>
    </div>
    <div class="event-card__badges">
      <span class="tour-badge tour-badge--${tourLabel.toLowerCase()}">${tourLabel}</span>
      <span class="status-badge status-badge--${event.status}">${STATUS_META[event.status].label}</span>
    </div>
    ${venueName ? `<p class="event-card__venue">${escapeHtml(venueName)}</p>` : ""}
    <p class="event-card__location">
      <span>${escapeHtml(buildCityCountryText(event))}</span>
      <span class="flag-chip" aria-hidden="true">${escapeHtml(getFlagEmoji(event.country) || "")}</span>
    </p>
    <p class="event-card__dates">${formatDate(event.startDate)} - ${formatDate(event.endDate)}</p>
    <div class="event-card__meta">
      <p class="event-card__surface">${escapeHtml(event.category || "ATP Tour")} · ${escapeHtml(formatSurface(event.surface))}</p>
    </div>
  `;

  button.addEventListener("click", () => {
    appState.selectedStackKey = getEventStackKey(event);
    appState.selectedEventId = event.id;
    renderEventList(appState.visibleEvents);

    const marker = markerIndex.get(event.id);
    if (marker) {
      const targetZoom = Math.max(map.getZoom(), 9);
      map.flyTo(marker.getLatLng(), targetZoom, {
        duration: 1.1,
      });
      marker.openPopup();
    }
  });

  return button;
}

function buildPopup(event) {
  const statusMeta = STATUS_META[event.status];
  const venueName = getVenueName(event);
  const tourLabel = getTourLabel(event);

  return `
    <article class="popup">
      <div class="popup__badges">
        <span class="tour-badge tour-badge--${tourLabel.toLowerCase()}">${tourLabel}</span>
        <span class="status-badge status-badge--${event.status}">${statusMeta.label}</span>
      </div>
      <h3>${escapeHtml(event.name)}</h3>
      ${venueName ? `<p class="popup__venue">${escapeHtml(venueName)}</p>` : ""}
      <p>${escapeHtml(buildLocationLabel(event))}</p>
      <p>${formatDate(event.startDate)} - ${formatDate(event.endDate)}</p>
      <p>${escapeHtml(event.category || "ATP Tour")} · ${escapeHtml(formatSurface(event.surface))}</p>
    </article>
  `;
}

function renderEventList(events) {
  if (events.length === 0) {
    eventListElement.innerHTML = '<div class="empty-state">当前筛选范围内暂无可展示赛事。</div>';
    return;
  }

  eventListElement.innerHTML = "";

  const selectedStackEvents = appState.selectedStackKey
    ? events.filter((event) => getEventStackKey(event) === appState.selectedStackKey)
    : [];
  const remainingEvents = selectedStackEvents.length > 0
    ? events.filter((event) => getEventStackKey(event) !== appState.selectedStackKey)
    : events;

  if (selectedStackEvents.length > 0) {
    const stackSection = document.createElement("section");
    stackSection.className = "event-list__section";
    stackSection.innerHTML = `
      <div class="event-list__section-head">
        <div>
          <p class="event-list__section-eyebrow">Map Focus</p>
          <h3 class="event-list__section-title">当前点位全部赛事</h3>
        </div>
        <button class="event-list__section-button" type="button">查看全部</button>
      </div>
    `;

    stackSection.querySelector(".event-list__section-button")?.addEventListener("click", () => {
      appState.selectedStackKey = null;
      appState.selectedEventId = null;
      renderEventList(appState.visibleEvents);
    });

    selectedStackEvents.forEach((event) => {
      stackSection.append(
        createEventCard(event, {
          active: event.id === appState.selectedEventId,
        })
      );
    });

    eventListElement.append(stackSection);
  }

  const listSection = document.createElement("section");
  listSection.className = "event-list__section";

  if (selectedStackEvents.length > 0) {
    listSection.innerHTML = `
      <div class="event-list__section-head">
        <div>
          <p class="event-list__section-eyebrow">Filtered List</p>
          <h3 class="event-list__section-title">当前筛选下的全部赛事</h3>
        </div>
      </div>
    `;
  }

  remainingEvents.forEach((event) => {
    listSection.append(createEventCard(event));
  });

  eventListElement.append(listSection);
}

function getMarkerTagMap(events) {
  const tags = new Map();

  getFlowConnections(events).forEach(({ fromEvent, toEvent, variant }) => {
    if (variant === "current") {
      tags.set(fromEvent.id, "last");
    }

    if (variant === "upcoming") {
      tags.set(toEvent.id, "next");
    }
  });

  return tags;
}

function addMarkers(events, markerTags) {
  markerLayer.clearLayers();
  markerIndex.clear();

  events.forEach((event) => {
    if (typeof event.lat !== "number" || typeof event.lng !== "number") {
      return;
    }

    const tag = markerTags.get(event.id);
    const tagMarkup = tag && tag !== "current"
      ? `<span class="map-marker__tag map-marker__tag--${tag}">${tag}</span>`
      : "";

    const marker = L.marker([event.lat, event.lng], {
      icon: L.divIcon({
        className: "map-marker",
        html: `
          <span class="map-marker__shell map-marker__shell--${(event.tour || "ATP").toLowerCase()}">
            ${buildMarkerSvg(event)}
            ${tagMarkup}
          </span>
        `,
        iconSize: [54, 34],
        iconAnchor: [12, 12],
        popupAnchor: [0, -8],
      }),
      zIndexOffset: getMarkerZIndex(event.status),
      title: `${event.name} - ${getVenueName(event) || event.city}`,
    }).bindPopup(buildPopup(event));

    marker.on("click", () => {
      appState.selectedStackKey = getEventStackKey(event);
      appState.selectedEventId = event.id;
      renderEventList(appState.visibleEvents);
      eventListElement.scrollTo({ top: 0, behavior: "smooth" });
    });

    marker.addTo(markerLayer);
    markerIndex.set(event.id, marker);
  });
}

function fitMapToEvents(events) {
  const bounds = events
    .filter((event) => typeof event.lat === "number" && typeof event.lng === "number")
    .map((event) => [event.lat, event.lng]);

  if (bounds.length === 0) {
    map.setView([20, 0], 2);
    return;
  }

  if (bounds.length === 1) {
    map.flyTo(bounds[0], 11, { duration: 1 });
    return;
  }

  map.fitBounds(bounds, {
    padding: [44, 44],
    maxZoom: 8,
  });
}

function sampleQuadraticBezier(start, control, end, steps = 32) {
  const points = [];

  for (let index = 0; index <= steps; index += 1) {
    const t = index / steps;
    const inverse = 1 - t;
    const lat = inverse * inverse * start.lat + 2 * inverse * t * control.lat + t * t * end.lat;
    const lng = inverse * inverse * start.lng + 2 * inverse * t * control.lng + t * t * end.lng;
    points.push(L.latLng(lat, lng));
  }

  return points;
}

function pointToSegmentDistance(point, start, end) {
  const dx = end.lng - start.lng;
  const dy = end.lat - start.lat;

  if (dx === 0 && dy === 0) {
    return Math.hypot(point.lng - start.lng, point.lat - start.lat);
  }

  const projection = ((point.lng - start.lng) * dx + (point.lat - start.lat) * dy) / (dx * dx + dy * dy);
  const clamped = Math.max(0, Math.min(1, projection));
  const projectedLng = start.lng + clamped * dx;
  const projectedLat = start.lat + clamped * dy;

  return Math.hypot(point.lng - projectedLng, point.lat - projectedLat);
}

function getPathDistanceToEvent(path, event) {
  let minDistance = Number.POSITIVE_INFINITY;

  for (let index = 0; index < path.length - 1; index += 1) {
    const segmentDistance = pointToSegmentDistance(event, path[index], path[index + 1]);
    minDistance = Math.min(minDistance, segmentDistance);
  }

  return minDistance;
}

function buildCurveCandidate(start, end, curvature, direction) {
  const deltaLat = end.lat - start.lat;
  const deltaLng = end.lng - start.lng;
  const distance = Math.hypot(deltaLat, deltaLng) || 1;
  const control = L.latLng(
    (start.lat + end.lat) / 2 + direction * (-deltaLng / distance) * curvature,
    (start.lng + end.lng) / 2 + direction * (deltaLat / distance) * curvature
  );

  return sampleQuadraticBezier(start, control, end);
}

function scoreCurveCandidate(path, startEvent, endEvent, events) {
  const directDistance = Math.hypot(endEvent.lat - startEvent.lat, endEvent.lng - startEvent.lng) || 1;
  const avoidanceRadius = Math.max(1.4, Math.min(4.2, directDistance * 0.12));
  let penalty = 0;

  events.forEach((event) => {
    if (
      event.id === startEvent.id ||
      event.id === endEvent.id ||
      typeof event.lat !== "number" ||
      typeof event.lng !== "number"
    ) {
      return;
    }

    const distanceToPath = getPathDistanceToEvent(path, event);
    if (distanceToPath < avoidanceRadius) {
      penalty += (avoidanceRadius - distanceToPath) * 100;
    }
  });

  let lengthPenalty = 0;
  for (let index = 0; index < path.length - 1; index += 1) {
    lengthPenalty += Math.hypot(path[index + 1].lat - path[index].lat, path[index + 1].lng - path[index].lng);
  }

  return penalty + lengthPenalty * 0.04;
}

function buildCurvedPath(fromEvent, toEvent, events) {
  const start = L.latLng(fromEvent.lat, fromEvent.lng);
  const end = L.latLng(toEvent.lat, toEvent.lng);
  const directDistance = Math.hypot(end.lat - start.lat, end.lng - start.lng) || 1;
  const curvatureSeed = Math.min(Math.max(directDistance * 0.18, 6), 24);
  const candidateCurvatures = [curvatureSeed, curvatureSeed * 1.35, curvatureSeed * 1.7, curvatureSeed * 2];
  let bestPath = sampleQuadraticBezier(start, L.latLng((start.lat + end.lat) / 2, (start.lng + end.lng) / 2), end);
  let bestScore = Number.POSITIVE_INFINITY;

  [1, -1].forEach((direction) => {
    candidateCurvatures.forEach((curvature) => {
      const candidate = buildCurveCandidate(start, end, curvature, direction);
      const score = scoreCurveCandidate(candidate, fromEvent, toEvent, events);
      if (score < bestScore) {
        bestScore = score;
        bestPath = candidate;
      }
    });
  });

  return bestPath;
}

function interpolateOnPath(path, progress) {
  const lengths = [];
  let totalLength = 0;

  for (let index = 0; index < path.length - 1; index += 1) {
    const dx = path[index + 1].lng - path[index].lng;
    const dy = path[index + 1].lat - path[index].lat;
    const segmentLength = Math.hypot(dx, dy);
    lengths.push(segmentLength);
    totalLength += segmentLength;
  }

  if (totalLength === 0) {
    return path[0];
  }

  let traveled = totalLength * progress;
  for (let index = 0; index < lengths.length; index += 1) {
    if (traveled <= lengths[index]) {
      const ratio = traveled / lengths[index];
      return L.latLng(
        path[index].lat + (path[index + 1].lat - path[index].lat) * ratio,
        path[index].lng + (path[index + 1].lng - path[index].lng) * ratio
      );
    }
    traveled -= lengths[index];
  }

  return path[path.length - 1];
}

function getArrowRotation(fromPoint, toPoint) {
  const dx = toPoint.lng - fromPoint.lng;
  const dy = toPoint.lat - fromPoint.lat;
  return Math.atan2(dx, dy) * (180 / Math.PI);
}

function addFlowArrow(fromEvent, toEvent, variant, events) {
  const path = buildCurvedPath(fromEvent, toEvent, events);
  const color = variant === "current" ? "#8f9499" : "#e0b11d";

  L.polyline(path, {
    color,
    weight: 3,
    opacity: 0.84,
    dashArray: "9 9",
    className: "event-flow",
    interactive: false,
  }).addTo(arrowLayer);
}

function drawEventFlow(events) {
  arrowLayer.clearLayers();

  getFlowConnections(events).forEach(({ fromEvent, toEvent, variant }) => {
    if (
      typeof fromEvent.lat === "number" &&
      typeof fromEvent.lng === "number" &&
      typeof toEvent.lat === "number" &&
      typeof toEvent.lng === "number"
    ) {
      addFlowArrow(fromEvent, toEvent, variant, events);
    }
  });
}

function renderTourFilters() {
  tourFilterElement.innerHTML = "";

  Object.entries(TOUR_META).forEach(([tour, meta]) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "tour-filter__button";
    if (appState.tourFilter === tour) {
      button.classList.add("tour-filter__button--active");
    }
    button.textContent = meta.label;
    button.addEventListener("click", () => {
      appState.tourFilter = tour;
      applyFilters();
      renderTourFilters();
    });
    tourFilterElement.append(button);
  });
}

function updateTimelineRangeVisual() {
  const startPercent = (appState.rangeStart / 11) * 100;
  const endPercent = (appState.rangeEnd / 11) * 100;
  timelineSliderRangeElement.style.left = `${startPercent}%`;
  timelineSliderRangeElement.style.right = `${100 - endPercent}%`;
}

function updateTimelineLabel() {
  const rangeLabel = appState.rangeStart === 0 && appState.rangeEnd === 11
    ? "全年赛事"
    : `${MONTH_LABELS[appState.rangeStart]} - ${MONTH_LABELS[appState.rangeEnd]}`;

  timelineRangeLabelElement.textContent = appState.focusMonth !== null
    ? `${rangeLabel} · 聚焦 ${MONTH_LABELS[appState.focusMonth]}`
    : rangeLabel;
}

function renderMonthButtons() {
  monthButtonsElement.innerHTML = "";

  MONTH_LABELS.forEach((label, monthIndex) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "timeline-month";
    if (monthIndex >= appState.rangeStart && monthIndex <= appState.rangeEnd) {
      button.classList.add("timeline-month--in-range");
    }
    if (appState.focusMonth === monthIndex) {
      button.classList.add("timeline-month--active");
    }
    button.textContent = label;
    button.addEventListener("click", () => {
      if (appState.focusMonth === monthIndex && appState.rangeStart === monthIndex && appState.rangeEnd === monthIndex) {
        appState.focusMonth = null;
        appState.rangeStart = 0;
        appState.rangeEnd = 11;
      } else {
        appState.focusMonth = monthIndex;
        appState.rangeStart = monthIndex;
        appState.rangeEnd = monthIndex;
      }
      updateTimelineUI();
      applyFilters();
    });
    monthButtonsElement.append(button);
  });
}

function updateTimelineUI() {
  monthStartInput.value = String(appState.rangeStart);
  monthEndInput.value = String(appState.rangeEnd);
  updateTimelineRangeVisual();
  updateTimelineLabel();
  renderMonthButtons();
}

function getVisibleEvents() {
  return appState.allEvents.filter((event) => {
    const matchesTour = appState.tourFilter === "all" || event.tour === appState.tourFilter;
    return matchesTour && eventInRange(event, appState.rangeStart, appState.rangeEnd);
  });
}

function getFocusEvents(events) {
  if (appState.focusMonth === null) {
    return events;
  }

  const focused = events.filter((event) => eventInMonth(event, appState.focusMonth));
  return focused.length > 0 ? focused : events;
}

function applyFilters() {
  const visibleEvents = getVisibleEvents();
  const sortedEvents = sortEvents(visibleEvents);
  appState.visibleEvents = sortedEvents;

  if (appState.selectedStackKey) {
    const selectedStackEvents = sortedEvents.filter((event) => getEventStackKey(event) === appState.selectedStackKey);
    if (selectedStackEvents.length === 0) {
      appState.selectedStackKey = null;
      appState.selectedEventId = null;
    } else if (!selectedStackEvents.some((event) => event.id === appState.selectedEventId)) {
      appState.selectedEventId = selectedStackEvents[0].id;
    }
  }

  const markerTags = getMarkerTagMap(sortedEvents);

  renderStats(sortedEvents);
  addMarkers(sortedEvents, markerTags);
  drawEventFlow(sortedEvents);
  renderEventList(sortedEvents);
  fitMapToEvents(getFocusEvents(sortedEvents));
}

function handleRangeInputChange(changedInput) {
  let start = Number(monthStartInput.value);
  let end = Number(monthEndInput.value);

  if (start > end) {
    if (changedInput === "start") {
      end = start;
      monthEndInput.value = String(end);
    } else {
      start = end;
      monthStartInput.value = String(start);
    }
  }

  appState.rangeStart = start;
  appState.rangeEnd = end;

  if (start === 0 && end === 11) {
    appState.focusMonth = null;
  } else if (start === end) {
    appState.focusMonth = start;
  } else if (appState.focusMonth !== null && (appState.focusMonth < start || appState.focusMonth > end)) {
    appState.focusMonth = null;
  }

  updateTimelineUI();
  applyFilters();
}

function attachTimelineEvents() {
  monthStartInput.addEventListener("input", () => handleRangeInputChange("start"));
  monthEndInput.addEventListener("input", () => handleRangeInputChange("end"));
}

async function bootstrap() {
  try {
    const { payload, source } = await loadScheduleData();

    appState.meta = payload.meta ?? {};
    appState.source = source;
    appState.allEvents = (payload.tournaments ?? []).map((event) => ({
      ...event,
      tour: event.tour || "ATP",
      status: deriveStatus(event),
    }));

    attachTimelineEvents();
    renderTourFilters();
    updateTimelineUI();
    applyFilters();
  } catch (error) {
    console.error(error);
    eventListElement.innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
  }
}

bootstrap();