import { useEffect, useState } from 'react'

import { api, type PhoneConfig } from '../api'

/** Why calls ring in the browser and not on the telephone: the missing settings, by name. */
export default function PhoneSetup() {
  const [phone, setPhone] = useState<PhoneConfig | null>(null)

  useEffect(() => {
    api.phoneConfig().then(setPhone, () => setPhone(null))
  }, [])

  if (!phone) return null
  return (
    <section className="border-t border-line pt-4">
      <h2 className="mb-2 text-[0.9375rem] font-medium">Phone calls</h2>
      {phone.ready ? (
        <p>All settings are there.</p>
      ) : (
        <>
          <p>Calls ring in the browser. Missing:</p>
          <ul className="list-disc break-all pl-5 font-mono text-sm">
            {phone.missing.map((name) => (
              <li key={name}>{name}</li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
