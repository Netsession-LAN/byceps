/* Bracket canvas parts: the vertical position of every match card, for
   regular brackets (centered on the predecessors) and FlatOut 2 brackets
   (spread over the first round). Loaded before bracket_canvas.js. */
{
  window.nsTourneyBracketCanvasParts = window.nsTourneyBracketCanvasParts || {};
  const parts = window.nsTourneyBracketCanvasParts;

  const firstRoundExtraGap = 2;

  const placeFirstRound = (cards, metrics, topByCard) => {
    let topCursor = parts.baseTopOf(metrics);
    cards.forEach((card) => {
      topByCard.set(card, topCursor);
      topCursor += metrics.cardHeight + metrics.rowGap + firstRoundExtraGap;
    });
  };

  const groupConnectionsByTarget = (connections) => {
    const targetConnectionsByCard = new Map();
    connections.forEach((connection) => {
      if (!targetConnectionsByCard.has(connection.targetCard)) {
        targetConnectionsByCard.set(connection.targetCard, []);
      }
      targetConnectionsByCard.get(connection.targetCard).push(connection);
    });
    return targetConnectionsByCard;
  };

  const predecessorCenters = (incomingConnections, topByCard, cardHeight) =>
    incomingConnections
      .map((connection) => connection.sourceCard)
      .filter(Boolean)
      .map((sourceCard) => topByCard.get(sourceCard))
      .filter((value) => Number.isFinite(value))
      .map((sourceTop) => sourceTop + (cardHeight / 2));

  const proposeTop = (cards, index, context) => {
    const { cardHeight, rowGap } = context.metrics;
    const centers = predecessorCenters(
      context.targetConnectionsByCard.get(cards[index]) || [],
      context.topByCard,
      cardHeight
    );
    if (centers.length > 0) {
      return parts.average(centers) - (cardHeight / 2);
    }
    if (index === 0) {
      return context.baseTop;
    }
    const previousCard = cards[index - 1];
    return (context.topByCard.get(previousCard) || context.baseTop) + cardHeight + rowGap;
  };

  const positionRound = (cards, context) => {
    let minTopForRound = context.baseTop;
    cards.forEach((card, index) => {
      let proposedTop = proposeTop(cards, index, context);
      if (!Number.isFinite(proposedTop)) {
        proposedTop = context.baseTop;
      }
      if (proposedTop < minTopForRound) {
        proposedTop = minTopForRound;
      }

      context.topByCard.set(card, proposedTop);
      minTopForRound = proposedTop + context.metrics.cardHeight + context.metrics.rowGap;
    });
  };

  const positionCards = (cardsByRound, connections, metrics, roundCount) => {
    const context = {
      metrics,
      baseTop: parts.baseTopOf(metrics),
      topByCard: new Map(),
      targetConnectionsByCard: groupConnectionsByTarget(connections),
    };

    placeFirstRound(cardsByRound.get(0) || [], metrics, context.topByCard);
    for (let roundIndex = 1; roundIndex < roundCount; roundIndex += 1) {
      positionRound(cardsByRound.get(roundIndex) || [], context);
    }

    return context.topByCard;
  };

  const flatout2FirstRoundSpan = (firstRoundCount, metrics) =>
    firstRoundCount > 0
      ? metrics.cardHeight
        + ((firstRoundCount - 1) * (metrics.cardHeight + metrics.rowGap + firstRoundExtraGap))
      : metrics.cardHeight;

  const positionFlatout2Round = (cards, baseTop, distributableSpan, topByCard) => {
    if (!cards.length) {
      return;
    }

    if (cards.length === 1) {
      topByCard.set(cards[0], baseTop + (distributableSpan / 2));
      return;
    }

    const step = distributableSpan / (cards.length - 1);
    cards.forEach((card, index) => {
      topByCard.set(card, baseTop + (index * step));
    });
  };

  const positionFlatout2Cards = (cardsByRound, metrics, roundCount) => {
    const baseTop = parts.baseTopOf(metrics);
    const topByCard = new Map();
    const firstRoundCards = cardsByRound.get(0) || [];
    placeFirstRound(firstRoundCards, metrics, topByCard);

    const firstRoundSpan = flatout2FirstRoundSpan(firstRoundCards.length, metrics);
    const distributableSpan = Math.max(0, firstRoundSpan - metrics.cardHeight);

    for (let roundIndex = 1; roundIndex < roundCount; roundIndex += 1) {
      positionFlatout2Round(
        cardsByRound.get(roundIndex) || [],
        baseTop,
        distributableSpan,
        topByCard
      );
    }

    return {
      topByCard,
      stageHeight: baseTop + firstRoundSpan + metrics.roundPadding,
    };
  };

  Object.assign(parts, { positionCards, positionFlatout2Cards });
}
