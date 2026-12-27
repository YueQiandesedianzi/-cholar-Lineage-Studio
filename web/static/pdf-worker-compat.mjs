// PDF.js uses Uint8Array#toHex to identify documents. Only patch the isolated
// module worker on older browsers, never the writing window or the vendor bundle.
import '/demo/assets/vendor/pdf.worker.min.mjs';

if (typeof Uint8Array.prototype.toHex !== 'function') {
  Object.defineProperty(Uint8Array.prototype, 'toHex', {
    configurable: true,
    writable: true,
    value() {
      let output = '';
      for (const byte of this) output += byte.toString(16).padStart(2, '0');
      return output;
    },
  });
}
