/* Bracket canvas parts: sizes from the CSS variables, round and card
   placement, stage size and connector lines. Loaded before
   bracket_canvas.js. */
{
  window.nsTourneyBracketCanvasParts = window.nsTourneyBracketCanvasParts || {};
  const parts = window.nsTourneyBracketCanvasParts;

  const getPxVar = (stage, name, fallback) => {
    const value = Number.parseFloat(
      getComputedStyle(stage).getPropertyValue(name)
    );
    return Number.isFinite(value) ? value : fallback;
  };

  const readMetrics = (stage) => {
    const roundWidthFromCss = getPxVar(stage, '--tournament-round-width', 208);
    const roundCardGap = 20;
    const titleHeight = getPxVar(stage, '--tournament-round-title-height', 30);
    const headerGap = getPxVar(stage, '--tournament-round-header-gap', 12);
    const roundPadding = getPxVar(stage, '--tournament-round-padding', 6);
    const cardMinHeight = getPxVar(stage, '--tournament-card-min-height', 58);
    const cardHeight = getPxVar(stage, '--tournament-card-height', cardMinHeight + 28);
    const rowGap = getPxVar(stage, '--tournament-row-gap', 8);
    const cardInset = getPxVar(stage, '--tournament-card-inset', 6);
    const cardInnerWidth = getPxVar(stage, '--tournament-card-width', 150);
    const roundWidth = Math.max(
      roundWidthFromCss,
      cardInnerWidth + (cardInset * 2)
    );
    return {
      roundCardGap,
      titleHeight,
      headerGap,
      roundPadding,
      cardHeight,
      rowGap,
      cardInnerWidth,
      roundWidth,
      cardOffsetX: Math.max(0, (roundWidth - cardInnerWidth) / 2),
      roundStride: cardInnerWidth + roundCardGap,
      baseTop: titleHeight + roundPadding + headerGap,
    };
  };

  const computePositioning = (view, cardsByRound, connections, metrics) => {
    if (view.isFlatout2Bracket) {
      return parts.positionFlatout2Cards(cardsByRound, metrics, view.rounds.length);
    }
    return {
      topByCard: parts.positionCards(
        cardsByRound,
        connections,
        metrics,
        view.rounds.length
      ),
      stageHeight: null,
    };
  };

  const findRoundAnchors = (cards, topByCard) => {
    const consolationCard = cards.find((card) => card.dataset.noConnectors === 'true') || null;
    const primaryFinalCard = cards.find((card) => card !== consolationCard) || null;
    return {
      consolationCard,
      primaryFinalTop: primaryFinalCard ? topByCard.get(primaryFinalCard) : null,
    };
  };

  // The match for third place goes below the final, same column.
  const cardTop = (card, round) => {
    const { cardHeight, rowGap } = round.metrics;
    let top = round.topByCard.get(card);
    if (card === round.consolationCard && Number.isFinite(round.primaryFinalTop)) {
      top = round.primaryFinalTop + (cardHeight * 1.5) + rowGap;
    }
    if (!Number.isFinite(top)) {
      top = round.nextTop;
    }
    return top;
  };

  const placeCard = (card, top, roundLeft, metrics, sizes) => {
    const { cardOffsetX, cardInnerWidth, cardHeight } = metrics;
    card.style.left = `${cardOffsetX}px`;
    card.style.right = 'auto';
    card.style.width = `${cardInnerWidth}px`;
    card.style.height = `${cardHeight}px`;
    card.style.top = `${top}px`;
    sizes.stageHeight = Math.max(sizes.stageHeight, top + cardHeight + metrics.roundPadding);
    sizes.maxCardRight = Math.max(
      sizes.maxCardRight,
      roundLeft + cardOffsetX + cardInnerWidth + cardOffsetX
    );
  };

  const placeRound = (roundElement, roundIndex, metrics, topByCard, sizes) => {
    const roundLeft = roundIndex * metrics.roundStride;
    roundElement.style.left = `${roundLeft}px`;
    roundElement.style.width = `${metrics.roundWidth}px`;

    const cards = Array.from(
      roundElement.querySelectorAll('.tournament-bracket-match-card')
    );
    const round = {
      ...findRoundAnchors(cards, topByCard),
      metrics,
      topByCard,
      nextTop: metrics.baseTop,
    };

    cards.forEach((card) => {
      const top = cardTop(card, round);
      placeCard(card, top, roundLeft, metrics, sizes);
      round.nextTop = top + metrics.cardHeight + metrics.rowGap;
    });
  };

  const stageWidthFor = (roundCount, metrics, maxCardRight) => {
    const baseStageWidth = (
      roundCount * metrics.cardInnerWidth
      + Math.max(0, roundCount - 1) * metrics.roundCardGap
      + (metrics.roundWidth - metrics.cardInnerWidth)
    );
    return Math.max(baseStageWidth, maxCardRight);
  };

  const applyStageSize = (view, width, height) => {
    view.stage.style.width = `${width}px`;
    view.stage.style.height = `${height}px`;
    view.rounds.forEach((round) => {
      round.style.height = `${height}px`;
    });
  };

  const toStageRect = (element, stageRect) => {
    const rect = element.getBoundingClientRect();
    return {
      left: rect.left - stageRect.left,
      top: rect.top - stageRect.top,
      right: rect.right - stageRect.left,
      bottom: rect.bottom - stageRect.top,
      width: rect.width,
      height: rect.height,
    };
  };

  const drawConnection = (svg, connection, stageRect) => {
    const sourceCard = connection.sourceCard;
    const targetCard = connection.targetCard;
    if (!sourceCard || !targetCard) {
      return;
    }

    const sourceRect = toStageRect(sourceCard, stageRect);
    const targetRect = toStageRect(targetCard, stageRect);
    const x1 = sourceRect.right;
    const y1 = sourceRect.top + (sourceRect.height / 2);

    // Draw connectors match-to-match for a clearer tournament tree.
    // Slightly overlap into the target card so the connector visually
    // closes flush with the card border (no tiny gap from anti-aliasing).
    const x2 = Math.max(0, targetRect.left);
    const y2 = targetRect.top + (targetRect.height / 2);

    const xMid = x1 + Math.max(12, (x2 - x1) * 0.5);

    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('class', 'tournament-bracket-line');
    path.dataset.sourceMatchId = connection.sourceMatchId;
    path.dataset.targetMatchId = connection.targetMatchId;
    path.setAttribute('d', `M ${x1} ${y1} H ${xMid} V ${y2} H ${x2}`);
    svg.append(path);
  };

  const drawLines = (view, width, height, connections) => {
    const svg = view.svg;
    if (!svg) {
      return;
    }

    svg.setAttribute('width', String(width));
    svg.setAttribute('height', String(height));
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.replaceChildren();

    const stageRect = view.stage.getBoundingClientRect();
    connections.forEach((connection) => {
      drawConnection(svg, connection, stageRect);
    });
  };

  const layoutBracket = (view) => {
    const metrics = readMetrics(view.stage);
    const sizes = {
      stageHeight: metrics.baseTop + metrics.cardHeight + metrics.roundPadding,
      maxCardRight: 0,
    };
    const { cardsByRound, cardsById } = parts.buildCardsByRound(view.stage);
    const connections = parts.buildConnections(cardsByRound, cardsById);
    const positioning = computePositioning(view, cardsByRound, connections, metrics);
    if (Number.isFinite(positioning.stageHeight)) {
      sizes.stageHeight = Math.max(sizes.stageHeight, positioning.stageHeight);
    }

    view.rounds.forEach((roundElement, roundIndex) => {
      placeRound(roundElement, roundIndex, metrics, positioning.topByCard, sizes);
    });

    const stageWidth = stageWidthFor(view.rounds.length, metrics, sizes.maxCardRight);
    applyStageSize(view, stageWidth, sizes.stageHeight);
    drawLines(view, stageWidth, sizes.stageHeight, connections);

    const { getHighlightedParticipantId, highlightParticipantPath } = view.api;
    if (getHighlightedParticipantId()) {
      highlightParticipantPath(getHighlightedParticipantId());
    }
  };

  parts.layoutBracket = layoutBracket;
}
