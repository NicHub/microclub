(() => {
  const scene = document.querySelector('.home-christmas');
  if (!scene) return;

  const canvas = scene.querySelector('canvas');
  const context = canvas.getContext('2d');
  if (!context) return;

  const hero = scene.closest('.home-cosmos');
  const overlay = scene.querySelector('.home-christmas__overlay');
  const greeting = overlay.querySelector('button');
  const greetingText = greeting.querySelector('.home-christmas__greeting-text');
  const greetingMain = greeting.querySelector('.home-christmas__greeting-main');
  const greetingAccent = greeting.querySelector('.home-christmas__greeting-accent');
  const burst = overlay.querySelector('.home-christmas__burst');
  const controls = scene.querySelector('.home-christmas__controls');
  const select = controls.querySelector('select');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const storageKey = 'home-christmas-effect';
  const flakes = [...'❄❅❆'];
  const characters = [...'01ABCDEF<>+*=⟐アイウエオカキクケコ'];
  const frameInterval = 1000 / 30;
  let entrance = [];
  let columns = [];
  let snowfall = [];
  let spiderPoints = [];
  let spiderTarget;
  let spiderTime = 0;
  let width = 0;
  let height = 0;
  let spacing = 0;
  let frame = 0;
  let previousFrame = null;
  let visible = false;
  let focusBeforeControls;

  function draw(elapsed) {
    context.clearRect(0, 0, width, height);
    if (scene.dataset.effect === 'snow') {
      drawSpiders(elapsed);
      drawSnow(elapsed);
    } else {
      drawDigitalRain(elapsed);
    }
    context.globalAlpha = 1;
  }

  function distanceSquared(a, b) {
    return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
  }

  // Adaptation de la démo “Spiders” de OUILOGIQUE:CH au canvas de Noël.
  function prepareSpiders() {
    const across = Math.min(20, Math.max(6, Math.round(width / 55)));
    const down = Math.min(20, Math.max(5, Math.round(height / 40)));
    spiderTarget = { x: width / 2, y: height / 3 };
    spiderTime = 0;
    spiderPoints = Array.from({ length: across * down }, (_, index) => {
      const x = (index % across + Math.random()) * width / across;
      const y = (Math.floor(index / across) + Math.random()) * height / down;
      return {
        x, y, originX: x, originY: y,
        phase: Math.random() * 2 * Math.PI,
        speed: .55 + Math.random() * .8,
        drift: 15 + Math.random() * 30,
        radius: 1.5 + Math.random() * 2,
      };
    });
    for (const point of spiderPoints) {
      point.neighbors = spiderPoints
        .filter(other => other !== point)
        .map(other => ({ point: other, distance: distanceSquared(point, other) }))
        .sort((a, b) => a.distance - b.distance)
        .slice(0, 5)
        .map(neighbor => neighbor.point);
    }
  }

  function drawSpiders(elapsed) {
    if (!spiderPoints.length) return;

    spiderTime += elapsed;
    for (const point of spiderPoints) {
      const phase = point.phase + spiderTime * point.speed;
      point.x = point.originX + Math.sin(phase) * point.drift;
      point.y = point.originY + Math.cos(phase * 1.3) * point.drift;
    }

    const radius = Math.min(200, width * .48);
    context.strokeStyle = '#ffe6a3';
    context.fillStyle = '#fff5ce';
    for (const point of spiderPoints) {
      const intensity = 1 - Math.sqrt(distanceSquared(point, spiderTarget)) / radius;
      if (intensity <= 0) continue;

      context.globalAlpha = .35 * intensity;
      context.beginPath();
      for (const neighbor of point.neighbors) {
        context.moveTo(point.x, point.y);
        context.lineTo(neighbor.x, neighbor.y);
      }
      context.stroke();
      context.globalAlpha = .72 * intensity;
      context.beginPath();
      context.arc(point.x, point.y, point.radius, 0, 2 * Math.PI);
      context.fill();
    }
  }

  function drawSnow(elapsed) {
    for (const flake of snowfall) {
      flake.y += flake.speed * elapsed;
      if (flake.y > height + flake.size) {
        flake.y = -flake.size;
        flake.x = Math.random() * width;
      }

      flake.phase += elapsed * flake.sway;
      const x = flake.x + Math.sin(flake.phase) * flake.size * 3;
      const edge = Math.min(1, Math.abs(2 * x / width - 1));
      context.globalAlpha = flake.opacity * (.35 + edge * .65);
      context.fillStyle = '#fff8db';
      if (flake.symbol) {
        context.font = `${flake.size * 3}px system-ui, sans-serif`;
        context.fillText(flake.symbol, x, flake.y);
      } else {
        context.beginPath();
        context.arc(x, flake.y, flake.size, 0, 2 * Math.PI);
        context.fill();
      }
    }
  }

  function drawDigitalRain(elapsed) {
    for (const column of columns) {
      const trail = column.length * spacing;
      const distance = height + trail;
      column.head += column.speed * elapsed;
      if (column.head > distance) {
        column.head -= distance;
        column.seed += 1;
      }

      // Atténue la pluie derrière le titre et le contenu de l’accueil.
      const edge = Math.abs(2 * column.x / width - 1);
      const intensity = .19 + edge * .79;
      const headRow = Math.floor(column.head / spacing);
      const progress = column.head / spacing - headRow;
      for (let row = 0; row < column.length; row += 1) {
        const cell = headRow - row;
        const y = cell * spacing;
        if (y < 0 || y > height + spacing) continue;

        // Chaque case s’allume en flocon puis se change en glyphe au passage de la pluie.
        const age = row + progress;
        const blend = Math.min(1, age / 2.5);
        const opacity = intensity * (1 - age / column.length) ** 1.4;
        const index = column.seed + cell * 13;
        if (blend < 1) {
          context.fillStyle = '#fffef4';
          context.globalAlpha = opacity * (1 - blend);
          context.fillText(flakes[index % flakes.length], column.x, y);
        }
        if (blend > 0) {
          context.fillStyle = '#effcf7';
          context.globalAlpha = opacity * blend;
          context.fillText(characters[index % characters.length], column.x, y);
        }
      }
    }
  }

  function tick(time) {
    frame = requestAnimationFrame(tick);
    if (previousFrame === null) previousFrame = time;
    if (time - previousFrame < frameInterval - 1) return;
    draw(Math.min(time - previousFrame, 50) / 1000);
    previousFrame = time;
  }

  function updatePlayback() {
    if (scene.dataset.effect && visible && !motion.matches && !document.hidden) {
      if (!frame) frame = requestAnimationFrame(tick);
    } else {
      cancelAnimationFrame(frame);
      frame = 0;
      previousFrame = null;
    }
  }

  function resize() {
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    if (!width || !height) return;

    const scale = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    context.setTransform(scale, 0, 0, scale, 0, 0);
    context.textAlign = 'center';
    spiderPoints = [];
    if (scene.dataset.effect === 'snow') {
      if (overlay.dataset.season === 'christmas') prepareSpiders();
      const count = Math.min(140, Math.max(24, Math.round(width * height / 9000)));
      snowfall = Array.from({ length: count }, (_, index) => ({
        x: Math.random() * width,
        y: Math.random() * height,
        size: index % 5 === 0 ? 3 + Math.random() * 3 : 1 + Math.random() * 2,
        speed: 14 + Math.random() * 34,
        sway: .5 + Math.random(),
        phase: Math.random() * 2 * Math.PI,
        opacity: .5 + Math.random() * .45,
        symbol: index % 5 === 0 ? flakes[index % flakes.length] : '',
      }));
    } else {
      context.font = `600 ${width < 640 ? 13 : 16}px ui-monospace, monospace`;
      spacing = width < 640 ? 19 : 23;
      const count = Math.max(1, Math.floor(width / (width < 640 ? 28 : 31)));
      columns = Array.from({ length: count }, (_, index) => ({
        x: (index + .5) * width / count,
        head: Math.random() * height,
        length: 9 + Math.floor(Math.random() * 9),
        speed: 55 + Math.random() * 85,
        seed: Math.floor(Math.random() * 1000),
      }));
    }
    draw(0);
  }

  function animateTextEntrance() {
    const text = document.querySelectorAll([
      'header nav a span:last-child',
      'header [data-main-navigation] > a',
      '.home-cosmos section :is(h1, h2, h3, p, time, a, .agenda-tag)',
      '.recent-articles-heading h2',
      '#main-content > section :is(h2, h3)',
      'footer :is(p, a)',
    ].join(', '));
    for (const [index, element] of text.entries()) {
      entrance.push(element.animate([
        { textShadow: 'none' },
        { textShadow: '0 0 3px #fff, 0 0 11px #ffdf77, 0 0 23px #ffb13d, 0 0 38px #fff3ae', offset: .32 },
        { textShadow: '0 0 4px #fff, 0 0 13px #a0fff5, 0 0 27px #75dcd0', offset: .63 },
        { textShadow: 'none' },
      ], { duration: 1700, delay: 180 + index % 8 * 65, easing: 'ease-out' }));
    }
  }

  function setSceneWidth() {
    scene.style.setProperty('--christmas-width', `${document.documentElement.clientWidth}px`);
  }

  function burstGreeting() {
    if (!controls.hidden && document.activeElement === greeting) select.focus({ preventScroll: true });
    greeting.hidden = true;
    if (motion.matches) return;

    const colors = ['#ffb532', '#ffe564', '#fff2b1', '#ff7144'];
    const sparks = document.createDocumentFragment();
    const count = 64;
    for (let index = 0; index < count; index += 1) {
      const angle = (index + Math.random()) * 2 * Math.PI / count;
      const distance = 12 + Math.random() * 44;
      const spark = document.createElement('span');
      spark.className = 'home-christmas__ember';
      spark.style.setProperty('--ember-x', `${Math.cos(angle) * distance}vmin`);
      spark.style.setProperty('--ember-y', `${Math.sin(angle) * distance}vmin`);
      spark.style.setProperty('--ember-size', `${2 + Math.random() * 5}px`);
      spark.style.setProperty('--ember-color', colors[index % colors.length]);
      spark.style.setProperty('--ember-duration', `${700 + Math.random() * 650}ms`);
      spark.addEventListener('animationend', () => {
        if (spark.parentNode !== burst) return;
        spark.remove();
        if (!burst.firstElementChild && !motion.matches) {
          scene.dataset.textEffects = '';
          animateTextEntrance();
          updatePlayback();
        }
      }, { once: true });
      sparks.append(spark);
    }
    burst.append(sparks);
  }

  function applyEffect() {
    for (const animation of entrance) animation.cancel();
    entrance = [];
    delete scene.dataset.textEffects;

    const selected = select.selectedOptions[0];
    const hasGreeting = Boolean(selected.dataset.greeting);
    canvas.hidden = selected.value === 'none';
    burst.replaceChildren();
    greeting.hidden = !hasGreeting;
    delete overlay.dataset.season;
    if (canvas.hidden) {
      delete scene.dataset.effect;
    } else {
      scene.dataset.effect = hasGreeting ? 'snow' : selected.value;
      if (hasGreeting) {
        overlay.dataset.season = selected.value;
        greetingMain.textContent = selected.dataset.greeting;
        greetingAccent.textContent = selected.dataset.accent;
        greeting.setAttribute('aria-label', `${selected.label} — Lance les étincelles`);
        for (const animation of greetingText.getAnimations()) animation.currentTime = 0;
      }
      resize();
    }
    previousFrame = null;
    updatePlayback();
  }

  try {
    const savedEffect = localStorage.getItem(storageKey);
    if (Array.from(select.options).some(option => option.value === savedEffect)) {
      select.value = savedEffect;
    }
  } catch {
    // Le sélecteur fonctionne aussi lorsque le stockage est indisponible.
  }
  select.addEventListener('change', () => {
    try {
      localStorage.setItem(storageKey, select.value);
    } catch {
      // Le choix reste actif pour cette visite.
    }
    applyEffect();
  });
  document.addEventListener('keydown', event => {
    if (event.defaultPrevented || event.isComposing || event.repeat || event.key.toLowerCase() !== 'l'
      || event.ctrlKey || event.metaKey || event.altKey) return;

    const target = event.target;
    if (target !== select && target instanceof HTMLElement
      && (target.isContentEditable || target.closest('input, textarea, select'))) return;

    event.preventDefault();
    if (controls.hidden) {
      focusBeforeControls = document.activeElement;
      controls.hidden = false;
      select.focus({ preventScroll: true });
    } else {
      controls.hidden = true;
      if (target === select) focusBeforeControls?.focus({ preventScroll: true });
    }
  });
  greeting.addEventListener('click', burstGreeting);
  window.addEventListener('pointermove', event => {
    if (!spiderPoints.length || canvas.hidden || event.pointerType === 'touch') return;
    const bounds = canvas.getBoundingClientRect();
    spiderTarget.x = event.clientX - bounds.left;
    spiderTarget.y = event.clientY - bounds.top;
  }, { passive: true });
  motion.addEventListener('change', () => {
    if (motion.matches) {
      for (const animation of entrance) animation.cancel();
      entrance = [];
      burst.replaceChildren();
      delete scene.dataset.textEffects;
    }
    updatePlayback();
  });
  document.addEventListener('visibilitychange', updatePlayback);
  setSceneWidth();
  new ResizeObserver(setSceneWidth).observe(document.documentElement);
  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    updatePlayback();
  }).observe(hero);
  // Place la superposition hors du contexte d’empilement isolé de l’accueil.
  document.body.append(overlay);
  applyEffect();
})();
