/* Swiss board parts: the layout of a whole board – columns, shift to the
   top, sidecar blocks around their anchor and the column heights. Loaded
   before swiss_boards.js. */
{
  window.nsTourneySwissBoardParts = window.nsTourneySwissBoardParts || {};
  const parts = window.nsTourneySwissBoardParts;

  const placeColumnBlocks = (desiredBlocks, centers, centerByNodeId) => {
    const minTop = desiredBlocks.reduce((value, item, index) => {
      return Math.min(value, centers[index] - (item.height / 2));
    }, Number.POSITIVE_INFINITY);
    const shift = minTop < 0 ? -minTop : 0;

    desiredBlocks.forEach(({ block, height }, index) => {
      const top = centers[index] - (height / 2) + shift;
      block.style.top = `${Math.round(top)}px`;
      centerByNodeId.set(
        block.dataset.swissNodeId,
        top + (height / 2)
      );
    });
  };

  const shiftToTop = (stage) => {
    const allBlocks = Array.from(
      stage.querySelectorAll('[data-swiss-node-id]')
    );
    const globalMinTop = allBlocks.reduce((minimum, block) => {
      return Math.min(minimum, parts.topOf(block));
    }, Number.POSITIVE_INFINITY);

    const appliedShift =
      Number.isFinite(globalMinTop) && globalMinTop > 0 ? globalMinTop : 0;

    if (appliedShift > 0) {
      allBlocks.forEach((block) => {
        block.style.top = `${Math.round(parts.topOf(block) - appliedShift)}px`;
      });
    }
  };

  const sidecarBlocks = (column) => {
    if (!column.classList.contains('is-sidecar')) {
      return null;
    }

    const body = parts.columnBody(column);
    if (!body) {
      return null;
    }

    const blocks = parts.blocksOf(body);
    if (blocks.length !== 2) {
      return null;
    }
    return { body, blocks };
  };

  const sourceCentersFor = (blocks, context) => {
    const sourceIds = Array.from(
      new Set(
        blocks.flatMap((block) =>
          context.incomingIdsByTargetId.get(block.dataset.swissNodeId) || []
        )
      )
    );
    return sourceIds
      .map((sourceId) => context.nodes.get(sourceId)?.element)
      .filter(Boolean)
      .map((sourceElement) => {
        const top = parts.getTopWithinStage(sourceElement, context.stage);
        return top + (sourceElement.offsetHeight / 2);
      })
      .filter((center) => Number.isFinite(center));
  };

  const anchorCenterInStage = (blocks, sourceCenters, stage) => {
    const roundPrefixMatch = /^(swiss-round-\d+)-/.exec(
      blocks[0].dataset.swissNodeId
    );
    const explicitRoundAnchor = roundPrefixMatch
      ? stage.querySelector(
        `[data-swiss-node-id="${roundPrefixMatch[1]}-2-2"]`
      )
      : null;
    return explicitRoundAnchor
      ? parts.getTopWithinStage(explicitRoundAnchor, stage)
        + (explicitRoundAnchor.offsetHeight / 2)
      : parts.average(sourceCenters);
  };

  const realignSidecar = (column, context) => {
    const sidecar = sidecarBlocks(column);
    if (!sidecar) {
      return;
    }

    const { body, blocks } = sidecar;
    const sourceCenters = sourceCentersFor(blocks, context);
    if (!sourceCenters.length) {
      return;
    }

    const anchorCenter =
      anchorCenterInStage(blocks, sourceCenters, context.stage)
      - parts.getTopWithinStage(body, context.stage);
    const [upperBlock, lowerBlock] = blocks
      .slice()
      .sort((a, b) => parts.topOf(a) - parts.topOf(b));
    const upperTop = anchorCenter - (context.gap / 2) - upperBlock.offsetHeight;
    const lowerTop = anchorCenter + (context.gap / 2);

    upperBlock.style.top = `${Math.round(upperTop)}px`;
    lowerBlock.style.top = `${Math.round(lowerTop)}px`;
  };

  const layoutSwissBoard = (board) => {
    const stage = parts.stageOf(board);
    const gap = parts.readGap(board);
    const columns = Array.from(
      stage.querySelectorAll('.tournament-swiss-column')
    );
    const nodes = parts.collectNodes(columns);
    const incomingIdsByTargetId = parts.collectIncoming(nodes);
    const context = {
      stage,
      gap,
      nodes,
      incomingIdsByTargetId,
      scale: parts.buildRowScale(nodes, columns, gap),
      centerByNodeId: new Map(),
    };

    columns.forEach((column) => parts.layoutColumn(column, context));
    shiftToTop(stage);
    columns.forEach((column) => realignSidecar(column, context));
    columns.forEach((column) => {
      const body = parts.columnBody(column);
      if (body) {
        parts.fitBodyHeight(body, parts.blocksOf(body));
      }
    });
  };

  Object.assign(parts, { placeColumnBlocks, layoutSwissBoard });
}
