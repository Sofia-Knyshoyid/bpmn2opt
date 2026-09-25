import { assign } from 'min-dash';
/**
 * Only a subset of BPMN elements is supported in this custom palette provider:
 * - Start Event
 * - End Event
 * - Intermediate Event
 * - Task
 * - Exclusive Gateway (XOR)
 * - Parallel Gateway (AND)
 */

export default function CustomPaletteProvider(
  palette,
  create,
  elementFactory,
  spaceTool,
  lassoTool,
  handTool,
  globalConnect,
  translate
) {
  this.create = create;
  this.elementFactory = elementFactory;
  this.spaceTool = spaceTool;
  this.lassoTool = lassoTool;
  this.handTool = handTool;
  this.globalConnect = globalConnect;
  this.translate = translate;

  palette.registerProvider(this);
}

CustomPaletteProvider.$inject = [
  'palette',
  'create',
  'elementFactory',
  'spaceTool',
  'lassoTool',
  'handTool',
  'globalConnect',
  'translate'
];

CustomPaletteProvider.prototype.getPaletteEntries = function () {
  var create = this.create;
  var elementFactory = this.elementFactory;
  var spaceTool = this.spaceTool;
  var lassoTool = this.lassoTool;
  var handTool = this.handTool;
  var globalConnect = this.globalConnect;
  var translate = this.translate;

  function createAction(type, group, className, title) {
    function click(event) {
      var shape = elementFactory.createShape({ type: type });
      create.start(event, shape);
    }

    return {
      group: group,
      className: className,
      title: translate(title),
      action: {
        dragstart: click,
        click: click
      }
    };
  }

  return {
    'hand-tool': {
      group: 'tools',
      className: 'bpmn-icon-hand-tool',
      title: translate('Hand tool'),
      action: {
        click: function (event) {
          handTool.activateHand(event);
        }
      }
    },
    'lasso-tool': {
      group: 'tools',
      className: 'bpmn-icon-lasso-tool',
      title: translate('Lasso tool'),
      action: {
        click: function (event) {
          lassoTool.activateSelection(event);
        }
      }
    },
    'space-tool': {
      group: 'tools',
      className: 'bpmn-icon-space-tool',
      title: translate('Space tool'),
      action: {
        click: function (event) {
          spaceTool.activateSelection(event);
        }
      }
    },
    'global-connect-tool': {
      group: 'tools',
      className: 'bpmn-icon-connection-multi',
      title: translate('Connect'),
      action: {
        click: function (event) {
          globalConnect.start(event);
        }
      }
    },
    'tool-separator': {
      group: 'tools',
      separator: true
    },

    'create.start-event': createAction(
      'bpmn:StartEvent',
      'event',
      'bpmn-icon-start-event-none',
      'Start Event'
    ),
    'create.intermediate-event': createAction(
      'bpmn:IntermediateThrowEvent',
      'event',
      'bpmn-icon-intermediate-event-none',
      'Intermediate Event'
    ),
    'create.end-event': createAction(
      'bpmn:EndEvent',
      'event',
      'bpmn-icon-end-event-none',
      'End Event'
    ),
    'create.task': createAction(
      'bpmn:Task',
      'activity',
      'bpmn-icon-task',
      'Task'
    ),
    'create.exclusive-gateway': createAction(
      'bpmn:ExclusiveGateway',
      'gateway',
      'bpmn-icon-gateway-xor',
      'XOR Gateway'
    ),
    'create.parallel-gateway': createAction(
      'bpmn:ParallelGateway',
      'gateway',
      'bpmn-icon-gateway-parallel',
      'AND Gateway'
    )
  };
};



