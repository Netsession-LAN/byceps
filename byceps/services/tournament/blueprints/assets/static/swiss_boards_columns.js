/* Swiss board parts: the record blocks of one column, centered on their
   sources and pushed apart where they overlap. Loaded before
   swiss_boards.js. */
{
  window.nsTourneySwissBoardParts = window.nsTourneySwissBoardParts || {};
  const parts = window.nsTourneySwissBoardParts;

  const desiredBlock = (block, index, context) => {
    const rowPosition = parts.rowPositionOf(block);
    const incomingIds = context.incomingIdsByTargetId.get(block.dataset.swissNodeId) || [];
    const incomingCenters = incomingIds
      .map((sourceId) => context.centerByNodeId.get(sourceId))
      .filter((center) => Number.isFinite(center));
    const center = incomingCenters.length
      ? parts.average(incomingCenters)
      : parts.rowCenterFor(context.scale, rowPosition);
    return {
      block,
      index,
      rowPosition,
      height: block.offsetHeight,
      desiredCenter: center,
    };
  };

  const compareDesiredBlocks = (a, b) => {
    if (a.desiredCenter !== b.desiredCenter) {
      return a.desiredCenter - b.desiredCenter;
    }
    if (a.rowPosition !== b.rowPosition) {
      return a.rowPosition - b.rowPosition;
    }
    return a.index - b.index;
  };

  const applySidecarSpread = (column, desiredBlocks, centers, gap) => {
    if (!column.classList.contains('is-sidecar') || desiredBlocks.length !== 2) {
      return;
    }

    const anchorCenter = parts.average(centers);
    const upper = desiredBlocks[0];
    const lower = desiredBlocks[1];
    centers[0] =
      anchorCenter - (gap / 2) - (lower.height / 2);
    centers[1] =
      anchorCenter + (gap / 2) + (upper.height / 2);
  };

  const relaxOverlaps = (desiredBlocks, centers, gap) => {
    let changed = false;
    for (let i = 0; i < desiredBlocks.length - 1; i += 1) {
      const current = desiredBlocks[i];
      const next = desiredBlocks[i + 1];
      const dynamicGap =
        gap
        + Math.max(
          0,
          (((current.height + next.height) / 2) - 54) * 0.16
        );
      const minNextCenter =
        centers[i] +
        (current.height / 2) +
        dynamicGap +
        (next.height / 2);
      if (centers[i + 1] < minNextCenter) {
        const overlap = minNextCenter - centers[i + 1];
        centers[i] -= overlap / 2;
        centers[i + 1] += overlap / 2;
        changed = true;
      }
    }
    return changed;
  };

  const resolveOverlaps = (desiredBlocks, centers, gap) => {
    for (let pass = 0; pass < 10; pass += 1) {
      if (!relaxOverlaps(desiredBlocks, centers, gap)) {
        break;
      }
    }
  };

  const groupMidpoint = (desiredBlocks, centers) => {
    const minGroupTop = desiredBlocks.reduce((value, item, index) => {
      return Math.min(value, centers[index] - (item.height / 2));
    }, Number.POSITIVE_INFINITY);
    const maxGroupBottom = desiredBlocks.reduce((value, item, index) => {
      return Math.max(value, centers[index] + (item.height / 2));
    }, Number.NEGATIVE_INFINITY);
    return (minGroupTop + maxGroupBottom) / 2;
  };

  const recenterGroup = (column, desiredBlocks, centers, targetMidpoint) => {
    if (column.classList.contains('is-sidecar') || desiredBlocks.length <= 1) {
      return;
    }

    const midpointDelta = targetMidpoint - groupMidpoint(desiredBlocks, centers);
    if (Number.isFinite(midpointDelta) && midpointDelta !== 0) {
      for (let i = 0; i < centers.length; i += 1) {
        centers[i] += midpointDelta;
      }
    }
  };

  const columnCenters = (column, desiredBlocks, gap) => {
    const centers = desiredBlocks.map((item) => item.desiredCenter);
    const targetGroupMidpoint = centers.length ? parts.average(centers) : 0;
    applySidecarSpread(column, desiredBlocks, centers, gap);
    resolveOverlaps(desiredBlocks, centers, gap);
    recenterGroup(column, desiredBlocks, centers, targetGroupMidpoint);
    return centers;
  };

  const layoutColumn = (column, context) => {
    const body = parts.columnBody(column);
    if (!body) {
      return;
    }

    const blocks = parts.blocksOf(body);
    const desiredBlocks = blocks.map((block, index) =>
      desiredBlock(block, index, context)
    );
    desiredBlocks.sort(compareDesiredBlocks);

    const centers = columnCenters(column, desiredBlocks, context.gap);
    parts.placeColumnBlocks(desiredBlocks, centers, context.centerByNodeId);
    parts.fitBodyHeight(body, blocks);
  };

  parts.layoutColumn = layoutColumn;
}
