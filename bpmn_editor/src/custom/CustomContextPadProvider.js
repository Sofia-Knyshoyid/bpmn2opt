// Custom context pad: keeps default entries but removes "Change element",
// which keeps the user from adding unsupported elements to the diagram

export default function CustomContextPadProvider(contextPad) {
  contextPad.registerProvider(this);
}

CustomContextPadProvider.$inject = ['contextPad'];

CustomContextPadProvider.prototype.getContextPadEntries = function (element) {
  return function (entries) {
    if (entries.replace) {
      delete entries.replace;
    }
    return entries;
  };
};