import { is } from 'bpmn-js/lib/util/ModelUtil';
import { getBusinessObject } from 'bpmn-js/lib/util/ModelUtil';
import { DurationField } from './parts/DurationProps';
import { ResourceField } from './parts/ResourceProps';
import { CostField } from './parts/CostProps';
import { ConditionsField } from './parts/ConditionsProps';
import { TimerValueField } from './parts/TimerValueProps';
import { DataObjectField } from './parts/DataObjectProps';
import { RepeatField } from './parts/RepeatProps';

function isTimerIntermediate(element) {
  if (!is(element, 'bpmn:IntermediateCatchEvent')) {
    return false;
  }
  var bo = getBusinessObject(element);
  var defs = bo.eventDefinitions || [];
  for (var i = 0; i < defs.length; i++) {
    if (defs[i].$type === 'bpmn:TimerEventDefinition') {
      return true;
    }
  }
  if (bo.timerValue != null && bo.timerValue !== '') {
    return true;
  }
  return false;
}

export default function SorPropertiesProvider(propertiesPanel, translate) {
  this.getGroups = function (element) {
    return function (groups) {
      // Task properties
      if (is(element, 'bpmn:Task')) {
        groups.push({
          id: 'sor-task',
          label: translate('Properties'),
          entries: [
            {
              id: 'duration',
              element: element,
              component: DurationField,
              isEdited: function () {
                return !!element.businessObject.duration;
              }
            },
            {
              id: 'resourceCompetencies',
              element: element,
              component: ResourceField,
              isEdited: function () {
                return !!element.businessObject.resourceCompetencies;
              }
            },
            {
              id: 'cost',
              element: element,
              component: CostField,
              isEdited: function () {
                return !!element.businessObject.cost;
              }
            },
            {
              id: 'repeat',
              element: element,
              component: RepeatField,
              isEdited: function () {
                return element.businessObject.repeats === 'true';
              }
            }
          ]
        });
      }

      // Sequence Flow conditions
      if (is(element, 'bpmn:SequenceFlow')) {
        groups.push({
          id: 'sor-conditions',
          label: translate('Conditions'),
          entries: [
            {
              id: 'sorConditions',
              element: element,
              component: ConditionsField,
              isEdited: function () {
                return !!element.businessObject.sorConditions;
              }
            }
          ]
        });
      }

      // Intermediate Timer Event
      if (isTimerIntermediate(element)) {
        groups = groups.filter(function (g) {
          return g.id !== 'timer' && g.id !== 'Timer';
        });

        groups.push({
          id: 'sor-timer',
          label: translate('Timer'),
          entries: [
            {
              id: 'timerValue',
              element: element,
              component: TimerValueField,
              isEdited: function () {
                return !!element.businessObject.timerValue;
              }
            }
          ]
        });
      }

      // Data Object
      if (is(element, 'bpmn:DataObjectReference')) {
        groups.push({
          id: 'sor-data-object',
          label: translate('Parameter'),
          entries: [
            {
              id: 'dataObjectParam',
              element: element,
              component: DataObjectField,
              isEdited: function () {
                return element.businessObject.setsParameter === 'true';
              }
            }
          ]
        });
      }

      return groups;
    };
  };

  propertiesPanel.registerProvider(500, this);
}

SorPropertiesProvider.$inject = ['propertiesPanel', 'translate'];